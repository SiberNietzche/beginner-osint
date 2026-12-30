"""Beginner OSINT giriş noktası."""
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import webbrowser
from collections import deque
from multiprocessing.connection import Listener
from pathlib import Path

if sys.stdout is None or sys.stderr is None:  # pencereli EXE'de konsol yoktur
    sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")

import cases
import catalog
import i18n
import paths
import shell
import updater

CHECK_EVERY = 6 * 3600
BOT_CHECK = r"""(() => {
  const t = document.title || '', b = document.body, text = b ? b.innerText.slice(0, 1500) : '';
  const bot = /^(just a moment|attention required|bir dakika|un momento|einen moment|ddos-guard|access denied|are you (a )?(human|robot)|robot değil|verify you are human|security check)/i.test(t)
    || /\/sorry\/|\/showcaptcha|\/checkcaptcha/i.test(location.pathname)
    || !!document.querySelector('#challenge-form,#challenge-running,#challenge-stage,#cf-challenge-running,#captcha-form,#px-captcha,.anomaly-modal__modal,.CheckboxCaptcha,iframe[src*="captcha-delivery.com"]')
    || (text.length < 700 && /verify (that )?you are (a )?human|i.?m not a robot|ben robot değilim|insan olduğunuzu|unusual traffic|olağan dışı trafik/i.test(text));
  return JSON.stringify({bot, url: location.href});
})()"""
PAGE_LIMIT = 4_000_000
MAX_NAMES = 8  # addan türetilip birlikte aranabilecek kullanıcı adı
FORMATS = {"html": ".html", "pdf": ".pdf", "json": ".json", "csv": ".csv", "graph-html": ".graph.html"}


class Api:
    def __init__(self):
        self._events, self._guard = deque(), threading.Lock()
        self._process = self._connection = self._window = None
        self._generation = 0
        self._busy = False
        self._update = {"state": "idle", "text": ""}
        self._available = None
        self._catalog_guard = threading.Lock()
        self._preview, self._preview_title, self._preview_for = None, "", None
        self._loaded = threading.Event()
        self._unsaved, self._asked = False, 0
        self._tor = False
        self._lang, self._guide = paths.load_state()["lang"], None

    # ---- durum
    def info(self):
        state = paths.load_state()
        _, version = updater.active_engine()
        previous = state["previous"]
        return {"engine": version, "auto": state["auto"], "terms": state["terms"], "lang": state["lang"], "update": self._update,
                "previous": previous if previous and previous != version else None}

    def set_lang(self, lang):
        if lang in i18n.LANGS:
            self._lang = lang
            paths.save_state(lang=lang)

    def open_guide(self):
        """Görsel kılavuz ayrı pencerede açılır; programın içindedir, internet gerekmez."""
        import webview

        page = paths.UI / "guide" / f"{self._lang if self._lang in i18n.LANGS else 'tr'}.html"
        if self._guide:
            try:
                self._guide.destroy()
            except Exception:  # noqa: BLE001 - pencere bu arada kapanmış olabilir
                pass
        titles = {"en": "User guide", "ku": "Rêbera bikaranînê"}
        window = self._guide = webview.create_window("Beginner OSINT: " + titles.get(self._lang, "Kullanım kılavuzu"), str(page), width=1180, height=860)
        window.events.closed += lambda: self._guide is window and setattr(self, "_guide", None)

    def accept_terms(self):
        paths.save_state(terms=True)

    def poll(self):
        with self._guard:
            batch = [self._events.popleft() for _ in range(min(1200, len(self._events)))]
        return {"events": batch, "update": self._update}

    def _push(self, generation, event):
        with self._guard:
            if generation == self._generation:
                self._events.append(event)

    def catalog(self):
        """Platform listesi; motor sürümü başına bir kez üretilip saklanır."""
        with self._catalog_guard:
            folder, version = updater.active_engine()
            cached = paths.HOME / f"catalog-{version}-{catalog.stamp()}.json"
            try:
                data = json.loads(cached.read_text(encoding="utf-8"))
                return {**data, "engine": version}
            except (OSError, ValueError):
                pass
            paths.HOME.mkdir(parents=True, exist_ok=True)
            fresh = paths.HOME / f"catalog-{uuid.uuid4().hex}.tmp"
            try:
                process = subprocess.run(paths.self_command("--catalog", folder, fresh), timeout=120, stdin=subprocess.DEVNULL,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                data = json.loads(fresh.read_text(encoding="utf-8"))
                if process.returncode:
                    return {"error": data.get("error", "Platform listesi okunamadı")}
                for old in paths.HOME.glob("catalog-*.json"):
                    old.unlink(missing_ok=True)
                fresh.replace(cached)
                return {**data, "engine": version}
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                return {"error": f"Platform listesi hazırlanamadı: {exc}"}
            finally:
                fresh.unlink(missing_ok=True)

    # ---- tarama
    def start(self, options):
        if not paths.load_state()["terms"]:
            return {"error": "Önce kullanım koşullarını onayla."}
        query = str(options.get("query", "")).strip()
        if not query or len(query) > 254 or any(ord(c) < 32 for c in query):
            return {"error": "Bir kullanıcı adı, e-posta veya telefon numarası yaz."}
        kind = options.get("kind")
        if kind == "username":
            query = query.lstrip("@")
        if not query:
            return {"error": "Bir kullanıcı adı yaz."}
        names = [str(n) for n in options.get("queries") or []]
        if names and (kind != "username" or len(names) > MAX_NAMES or not all(re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,29}", n) for n in names)):
            return {"error": f"En fazla {MAX_NAMES} kullanıcı adı seç."}
        platforms = [str(p) for p in (options.get("platforms") or [])][:50]
        category = options.get("category")
        if category and category not in dict(catalog.CATEGORIES):
            return {"error": "Kategori bulunamadı."}
        clean = {"query": query, "queries": list(dict.fromkeys(names)), "kind": kind if kind in ("username", "email", "phone") else "auto",
                 "concurrency": min(100, max(5, int(options.get("concurrency", 60)))), "timeout": 15,
                 "platforms": platforms, "category": category or None,
                 **{name: bool(options.get(name)) for name in ("fast", "tor", "nsfw", "recursive", "verify", "deep", "wide")}}
        return self._launch(clean)

    def _launch(self, clean):
        self._end_worker()
        self._tor, self._preview_for = clean["tor"], None
        with self._guard:
            self._generation += 1
            generation = self._generation
            self._events.clear()
        self._busy = True
        threading.Thread(target=self._run_worker, args=(generation, clean), daemon=True).start()
        return {"ok": True}

    def _start_worker(self, address, key, folder):
        """Tarama işlemini başlatır ve bağlanmasını bekler."""
        with Listener(address, authkey=key) as listener:
            process = self._process = subprocess.Popen(
                paths.self_command("--worker", address), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                env={**os.environ, "CGUI_KEY": key.hex(), "CGUI_ENGINE": str(folder)})
            box = []
            accepting = threading.Thread(target=lambda: box.append(listener.accept()), daemon=True)
            accepting.start()
            while accepting.is_alive() and process.poll() is None:
                accepting.join(0.2)
            if not box:
                raise RuntimeError("Tarama işlemi başlatılamadı")
            return box[0]

    def _run_worker(self, generation, options):
        folder, version = updater.active_engine()
        key = secrets.token_bytes(32)
        finished = False
        try:
            with tempfile.TemporaryDirectory(prefix="bosint-") as private:  # soket klasörüne yalnızca bu kullanıcı girebilir
                address = r"\\.\pipe\consensus-gui-" + secrets.token_hex(16) if shell.WINDOWS else str(Path(private) / "s")
                connection = self._start_worker(address, key, folder)
            if generation != self._generation:
                connection.close()
                return
            self._connection = connection
            connection.send(options)
            while True:
                event = connection.recv()
                if event["t"] == "engine_failed":
                    finished = True
                    if folder != paths.BUNDLED_ENGINE:
                        paths.save_state(active=None, previous=None, skip=version)
                        event["text"] = f"Motor {version} yüklenemedi. Gömülü motora dönüldü; taramayı yeniden başlat."
                if event["t"] in ("done", "failed"):
                    finished = True
                if finished and generation == self._generation:
                    self._busy = False
                self._push(generation, event)
        except (EOFError, OSError, RuntimeError) as exc:
            if generation == self._generation:
                self._busy = False
                if not finished:
                    self._push(generation, {"t": "failed", "text": str(exc) or "Tarama işlemi beklenmedik biçimde kapandı"})

    def _end_worker(self):
        process, connection = self._process, self._connection
        self._process = self._connection = None
        quit_sent = False
        if connection:
            if not self._busy:
                try:
                    connection.send({"c": "quit"})
                    quit_sent = True
                except OSError:
                    pass
            else:
                connection.close()
        if process and process.poll() is None:
            if quit_sent:
                try:
                    process.wait(4)  # son kararın diske yazılması tamamlansın
                except subprocess.TimeoutExpired:
                    pass
            if process.poll() is None:
                process.kill()

    def _command(self, **command):
        try:
            if self._connection:
                self._connection.send(command)
                return True
        except OSError:
            pass
        return False

    def stop(self):
        return self._command(c="stop")

    def pause(self):
        return self._command(c="pause")

    def resume(self):
        return self._command(c="resume")

    def review(self, index, decision, note):
        """Kararı rapora işler. Değerler motorun kendi inceleme alanıyla aynıdır."""
        if decision not in ("relevant", "unrelated", "unreviewed") or not isinstance(index, int) or index < 0:
            return False
        return self._command(c="review", i=index, decision=decision, note=str(note)[:2000])

    # ---- vakalar
    def cases(self):
        return cases.listing()

    def save_case(self, case_id, name):
        """Yeni vaka için case_id boş gelir; sonuç "case_saved" olayıyla döner."""
        name = " ".join(str(name).split())[:80]
        if self._busy or not name:
            return {"error": "Vaka adını yaz." if not name else "Tarama bitince kaydedebilirsin."}
        case_id = case_id or cases.new_id()
        cases.folder(case_id)
        return {"ok": True, "id": case_id} if self._command(c="save_case", id=case_id, name=name) else {"error": "Kaydedilecek sonuç yok."}

    def open_case(self, case_id):
        try:
            meta = cases.meta(case_id)
        except (OSError, ValueError) as exc:
            return {"error": f"Vaka açılamadı: {exc}"}
        self._launch({"case": case_id, "query": meta["query"], "kind": meta["kind"], "tor": bool(meta.get("tor"))})
        return {"ok": True, "case": meta}

    def delete_case(self, case_id):
        try:
            cases.delete(case_id)
            return {"ok": True}
        except (OSError, ValueError) as exc:
            return {"error": f"Vaka silinemedi: {exc}"}

    def open_evidence(self, case_id, number, screenshot):
        try:
            path = cases.evidence_path(case_id, number, screenshot)
            if not path.exists():
                return {"error": "Kanıt dosyası bulunamadı."}
            shell.open_path(path)
            return {"ok": True}
        except (OSError, ValueError, TypeError) as exc:
            return {"error": f"Kanıt açılamadı: {exc}"}

    def keep_evidence(self, index, url, title):
        """Sayfayı inceleme penceresinde açar, yüklenince o anki halini kanıt olarak saklar."""
        if not isinstance(index, int) or index < 0:
            return {"error": "Bu bulgu için kanıt saklanamıyor."}
        if self._tor:
            return {"ok": True} if self._command(c="evidence", i=index, page=None) else {"error": "Kanıt saklanamadı."}
        if not self._preview or self._preview_for != url:
            self._loaded.clear()
            opened = self.preview(url, title)
            if "error" in opened:
                return opened
            if not self._loaded.wait(25):
                return {"error": "Sayfa zamanında yüklenmedi. Açılan pencerede yüklenince düğmeye yeniden bas."}
            time.sleep(2.5)  # geç gelen içerik ve doğrulama ekranı için
        window = self._preview
        try:
            state = json.loads(window.run_js(BOT_CHECK))
            if state["bot"]:
                return {"error": "Sayfada bot koruması var. Açılan pencerede doğrulamayı elle geç, sonra \"Kanıt sakla\"ya yeniden bas."}
            if not re.match(r"https?://", state["url"], re.I):
                return {"error": "Sayfa açılamadığı için kanıt saklanmadı."}
            page = {"url": state["url"], "title": str(window.run_js("document.title") or ""), "html": window.run_js("document.documentElement.outerHTML"),
                    "png": shell.screenshot(window), "method": "Program içi tarayıcı penceresi"}
        except Exception:  # noqa: BLE001
            return {"error": "Sayfa okunamadı. Tamamen yüklenmesini bekleyip yeniden dene."}
        if not isinstance(page["html"], str) or len(page["html"]) > PAGE_LIMIT:
            return {"error": "Sayfa saklanamayacak kadar büyük."}
        return {"ok": True} if self._command(c="evidence", i=index, page=page) else {"error": "Kanıt saklanamadı."}

    # ---- Telegram
    def telegram(self, channel, words, before, tor):
        import telegram
        from worker import TOR_PROXY
        return telegram.search(channel, words, before, TOR_PROXY if tor else None)

    # ---- IP ve alan adı
    def network(self, text, tor):
        import netinfo
        from worker import TOR_PROXY
        return netinfo.lookup(str(text)[:300], TOR_PROXY if tor else None)

    def ip_text(self, text):
        """E-posta başlığını veya metni bu bilgisayarda okur; hiçbir yere göndermez."""
        import iptext
        try:
            return iptext.read(text)
        except Exception as exc:  # noqa: BLE001 - yabancı metin; pencere yanıtsız kalmasın
            return {"error": f"Metin okunamadı: {type(exc).__name__}"}

    # ---- kapanış
    def set_unsaved(self, unsaved):
        self._unsaved = bool(unsaved)

    def _closing(self):
        """İlk kapatma isteğinde kaydedilmemiş sonuç sorulur; ikinci istek her zaman kapatır."""
        if not self._unsaved or time.time() - self._asked < 20:
            return True
        self._asked = time.time()
        self._push(self._generation, {"t": "closing"})
        return False

    def close_program(self):
        self._unsaved = False
        self._window.destroy()

    def archive(self, index):
        """Bulgunun adresini internet arşivinde arar; yanıt "archive" olayıyla gelir."""
        return isinstance(index, int) and index >= 0 and self._command(c="archive", i=index)

    def preview(self, url, title):
        """Sayfayı program içindeki ayrı bir pencerede açar; sayfa programın işlevlerine erişemez."""
        import webview

        if not isinstance(url, str) or not re.fullmatch(r"https?://[^\s]+", url, re.I):
            return {"error": "Bu adres açılamıyor."}
        if self._tor:
            return {"error": "Bu arama Tor üzerinden yapıldı. Program içi görüntüleme Tor kullanmaz ve IP adresini gösterir; adresi kopyalayıp Tor Browser'da aç."}
        self._preview_for = url
        title = self._preview_title = i18n.tr("İnceleme: " + str(title)[:80], self._lang)
        if self._preview:
            try:
                self._preview.load_url(url)
                self._preview.set_title(title)
                self._preview.show()
                return {"ok": True}
            except Exception:  # noqa: BLE001 - pencere bu arada kapanmış olabilir
                self._preview = None
        window = webview.create_window(title, url, width=1040, height=780)
        window.events.closed += self._preview_closed
        window.events.loaded += self._loaded.set
        window.events.loaded += lambda: threading.Thread(target=self._look_for_bot_wall, args=(window,), daemon=True).start()
        self._preview = window
        return {"ok": True}

    def _preview_closed(self):
        self._preview = None
        self._push(self._generation, {"t": "preview", "bot": False, "open": False})

    def _look_for_bot_wall(self, window):
        """Korumayı aşmaya çalışmaz; yalnızca kullanıcıya elle geçmesi gerektiğini bildirir."""
        for wait in (0.4, 2.5):  # bazı doğrulama ekranları sayfadan sonra belirir
            time.sleep(wait)
            if window is not self._preview:
                return
            try:
                state = json.loads(window.run_js(BOT_CHECK))
                window.set_title(i18n.tr("BOT KORUMASI: doğrulamayı elle geç", self._lang) if state["bot"] else self._preview_title)
            except Exception:  # noqa: BLE001 - sayfa bu arada değişmiş veya pencere kapanmış olabilir
                continue
            self._push(self._generation, {"t": "preview", "bot": state["bot"], "open": True, "url": state["url"]})
            if state["bot"]:
                return

    def read_preview(self):
        """Kullanıcının açtığı sayfada numaranın yayımlandığı bölümü bulguya çevirir; yanıt "page" olayıyla gelir."""
        window = self._preview
        if not window:
            return {"error": "Açık bir sayfa yok. Önce bir arama başlatıp sonuçlardan birini aç."}
        try:
            state = json.loads(window.run_js(BOT_CHECK))
            if state["bot"]:
                return {"error": "Sayfada bot koruması var. Açılan pencerede doğrulamayı elle geç, sonra yeniden dene."}
            if not re.match(r"https?://", state["url"], re.I):
                return {"error": "Bu sayfa okunamıyor."}
            html = window.run_js("document.documentElement.outerHTML")
        except Exception:  # noqa: BLE001
            return {"error": "Sayfa okunamadı. Tamamen yüklenmesini bekleyip yeniden dene."}
        if not isinstance(html, str) or len(html) > PAGE_LIMIT:
            return {"error": "Sayfa okunamayacak kadar büyük."}
        if not self._command(c="page", url=state["url"], html=html):
            return {"error": "Bilgi eklenemedi. Taramayı yeniden başlatman gerekebilir."}
        return {"ok": True}

    def _close_preview(self):
        for window in filter(None, (self._preview, self._guide)):
            try:
                window.destroy()
            except Exception:  # noqa: BLE001
                pass

    def export(self, fmt, everything):
        import webview

        if fmt not in FORMATS or self._busy:
            return False
        chosen = self._window.create_file_dialog(webview.FileDialog.SAVE, save_filename=time.strftime("beginner-osint-%Y%m%d-%H%M") + FORMATS[fmt])
        if not chosen:
            return False
        path = chosen if isinstance(chosen, str) else chosen[0]
        return self._command(c="export", fmt=fmt, path=path, all=bool(everything), lang=self._lang)

    def open_url(self, url):
        if isinstance(url, str) and re.fullmatch(r"https?://[^\s]+", url, re.I):
            webbrowser.open(url)

    # ---- güncelleme
    def set_auto(self, enabled):
        paths.save_state(auto=bool(enabled))
        if enabled:
            threading.Thread(target=self._check, args=(True,), daemon=True).start()

    def check_update(self):
        threading.Thread(target=self._check, args=(False,), daemon=True).start()

    def install_update(self):
        if self._available:
            threading.Thread(target=self._install, daemon=True).start()

    def rollback(self):
        try:
            self._set("current", f"Motor {updater.rollback()} sürümüne dönüldü")
        except (updater.UpdateError, OSError) as exc:
            self._set("error", str(exc))

    def _set(self, state, text):
        self._update = {"state": state, "text": text}

    def _check(self, automatic):
        if self._update["state"] in ("checking", "installing"):
            return
        self._set("checking", "Güncelleme denetleniyor")
        try:
            release = updater.latest()
            current, state = updater.active_engine()[1], paths.load_state()
            if updater.parse_version(release["version"]) <= updater.parse_version(current):
                self._set("current", "Motor güncel")
                return
            self._available = release
            if automatic and state["auto"] and state["skip"] != release["version"]:
                self._install()
            else:
                self._set("available", f"{release['version']} hazır")
        except Exception as exc:  # noqa: BLE001 - ağ yokken program çalışmaya devam eder
            self._set("error", f"Denetlenemedi: {exc}"[:200])

    def _install(self):
        release = self._available
        self._set("installing", f"{release['version']} kuruluyor")
        try:
            updater.install(release, lambda text: self._set("installing", text))
            self._available = None
            self._set("updated", f"{release['version']} kuruldu; sonraki tarama bunu kullanır")
        except updater.NeedsRebuild as exc:
            self._set("rebuild", str(exc))
        except Exception as exc:  # noqa: BLE001
            self._set("error", f"Kurulamadı, mevcut motor korunuyor: {exc}"[:300])

    def _automation(self):
        while True:
            if paths.load_state()["auto"]:
                self._check(True)
            time.sleep(CHECK_EVERY)


def gui():
    if shell.sandbox_blocked():
        return shell.explain_blocked(paths.load_state()["lang"])
    import webview

    webview.settings["ALLOW_FILE_URLS"] = False
    shell.harden()

    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = False  # yeni sekme isteyen sonuç aynı inceleme penceresinde açılsın
    api = Api()
    api._window = webview.create_window("Beginner OSINT", str(paths.UI / "index.html"), js_api=api, width=1360, height=860,
                                        min_size=(980, 660), background_color="#000000", text_select=True)
    api._window.events.closing += api._closing
    api._window.events.closed += api._end_worker
    api._window.events.closed += api._close_preview
    threading.Thread(target=api._automation, daemon=True).start()
    webview.start()
    api._end_worker()


def main():
    shell.prepare()
    arguments = sys.argv[1:]
    if arguments[:1] == ["--worker"] and len(arguments) == 2:
        import worker
        return worker.main(arguments[1])
    if arguments[:1] == ["--probe"] and len(arguments) == 3:
        import worker
        return worker.probe(Path(arguments[1]), arguments[2])
    if arguments[:1] == ["--catalog"] and len(arguments) == 3:
        import worker
        return worker.write_catalog(Path(arguments[1]), arguments[2])
    if arguments:  # motorun "python -m ..." çağrıları ikinci bir pencere açmamalı
        return 2
    gui()
    return 0


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code or 0)
