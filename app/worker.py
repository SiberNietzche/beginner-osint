"""Tek bir taramayı ayrı işlemde yürütür; arayüzle yalnızca yerel, kimlik doğrulamalı boru üzerinden konuşur."""
import asyncio
import copy
import json
import os
import re
import sys
import threading
import traceback
from multiprocessing.connection import Client
from pathlib import Path

import paths


def use_engine(folder):
    os.environ["CONSENSUS_HOME"] = str(paths.HOME / "consensus-home")
    sys.path.insert(0, str(folder))


TOR_PROXY = "socks5h://127.0.0.1:9050"  # "h": alan adını Tor çözer; socks5:// libcurl'de yerel DNS kullanır


def only_loopback():
    """Tor kipinde Python'dan yapılan her doğrudan bağlantıyı ve DNS sorgusunu reddeder."""
    import ipaddress

    import dns.asyncresolver
    import dns.resolver

    def refuse(*args, **kwargs):
        raise dns.resolver.NoNameservers()

    dns.resolver.Resolver.resolve = dns.asyncresolver.Resolver.resolve = refuse

    def allowed(host):
        host = host.decode("ascii", "replace") if isinstance(host, bytes) else host
        if host in (None, "", "localhost"):
            return True
        try:
            return ipaddress.ip_address(host).is_loopback
        except ValueError:
            return False

    def guard(event, args):
        if event == "socket.getaddrinfo":
            host = args[0]
        elif event in ("socket.connect", "socket.sendto") and isinstance(args[1], tuple):
            host = args[1][0]
        elif event == "socket.gethostbyname":
            host = args[0]
        else:
            return
        if not allowed(host):
            raise OSError("Tor kipinde doğrudan bağlantı engellendi")

    sys.addaudithook(guard)


def for_pdf(summary):
    """Motorun PDF raporu inceleme kararını yazmaz; kopya üzerinde görünür alan olarak eklenir."""
    summary = copy.copy(summary)
    findings = []
    for finding in summary.findings:
        review = finding.extra.get("_analyst_review")
        if review and (review["note"] or review["decision"] != "unreviewed"):
            finding = copy.copy(finding)
            finding.extra = {"analyst_decision": review["decision"], **({"analyst_note": review["note"]} if review["note"] else {}),
                             **finding.extra}
        findings.append(finding)
    summary.findings = findings
    return summary


def save_pdf(save, summary, path, everything):
    """PDF yazı tipinde bulunmayan karakterler (Çince, emoji...) raporu iptal etmesin; yerlerine □ konur."""
    from consensus_osint.core import reports
    from reportlab.pdfbase import pdfmetrics

    glyphs = getattr(pdfmetrics.getFont(reports._pdf_font()).face, "charToGlyph", None)
    original, missing = reports._clean_text, set()

    def clean(*args, **kwargs):
        text = original(*args, **kwargs)
        lost = {c for c in set(text) if not c.isspace() and not (glyphs.get(ord(c)) if glyphs is not None else ord(c) < 256)}
        missing.update(lost)
        mark = "\u25a1" if glyphs and glyphs.get(0x25A1) else "?"
        return "".join(mark if c in lost else c for c in text) if lost else text
    reports._clean_text = clean
    try:
        return save(for_pdf(summary), path, "pdf", include_all=everything), len(missing)
    finally:
        reports._clean_text = original


def decoded_responses():
    """Motor, açılmış metni sitenin content-encoding başlığıyla yeniden Response yapıyor; httpx de onu
    ikinci kez açmaya çalışıp hata veriyordu (YouTube, TikTok, Medium...). str metin sıkıştırılmış olamaz."""
    import httpx

    original = httpx.Response.__init__

    def init(self, *args, **kwargs):
        if isinstance(kwargs.get("text"), str) and kwargs.get("headers") is not None:
            headers = httpx.Headers(kwargs["headers"])
            headers.pop("content-encoding", None)
            kwargs["headers"] = headers
        original(self, *args, **kwargs)

    httpx.Response.__init__ = init


def telegram_identity():
    """Telegram başlığı "Telegram: View @ad" biçiminde olduğundan motor var olan hesabı da belirsiz sayar.

    Profil başlığı bölümü yalnızca var olan hesaplarda bulunur; adın kendisi de sayfanın uygulama
    bağlantısında birebir geçmelidir. İkisi birlikte yoksa motorun kendi kararı geçerlidir.
    """
    from consensus_osint.core import username_checker as checker

    original = getattr(checker, "profile_names_query", None)
    if original is None:
        return

    def names(text, query):
        return original(text, query) or bool(query and "tgme_page_title" in text and re.search(
            r'property="al:ios:url" content="tg://resolve\?domain=' + re.escape(query) + '"', text, re.I))

    checker.profile_names_query = names


def probe(folder, result):
    report = {"ok": False}
    try:
        use_engine(folder)
        import consensus_osint
        from consensus_osint.cli import Scanner, build_parser  # noqa: F401
        from consensus_osint.core import reports  # noqa: F401
        from consensus_osint.core.modules import all_modules
        from consensus_osint.core.sitesdb import SiteDB

        modules = {kind: len(all_modules(kind=kind)) for kind in ("username", "email", "phone")}
        report = {"ok": True, "version": consensus_osint.__version__, "sites": len(SiteDB.load().sites), "modules": modules,
                  "origin": consensus_osint.__file__}
        if report["sites"] < 1000 or not modules["username"] or not modules["email"]:
            report.update(ok=False, error=f"katalog eksik: {report['sites']} site, {modules}")
        for fmt in ("html", "pdf", "graph-html", "csv", "json"):
            from consensus_osint.core.models import ScanSummary
            reports.render(ScanSummary(), fmt, True)
    except BaseException as exc:  # noqa: BLE001
        report.update(ok=False, error=f"{type(exc).__name__}: {exc}")
    Path(result).write_text(json.dumps(report), encoding="utf-8")
    return 0 if report["ok"] else 1


def write_catalog(folder, result):
    try:
        use_engine(folder)
        import catalog
        catalog.write(result)
        return 0
    except Exception as exc:  # noqa: BLE001
        Path(result).write_text(json.dumps({"error": f"{type(exc).__name__}: {exc}"}), encoding="utf-8")
        return 1


def build_arguments(options, kind):
    argv = [kind, "--quiet", "--no-update-check", "--concurrency", str(int(options["concurrency"])),
            "--timeout", str(int(options["timeout"]))]
    if options["fast"] and kind != "phone":
        argv.append("--fast")
    if options.get("site"):
        argv += ["--site", options["site"]]
    for name in ("tor", "nsfw", "recursive"):
        if options.get(name):
            argv.append("--" + name)
    if options.get("tor"):
        argv += ["--proxy", TOR_PROXY]
    if options.get("verify"):
        argv.append("--verify-negative")
    return [*argv, "--", (options.get("queries") or [options["query"]])[0]]


def row(finding, assessment, index=None):
    label, explanation, _ = assessment(finding)
    fields = {}
    for key, value in finding.extra.items():
        if not str(key).startswith("_") and value not in (None, "", [], {}) and len(fields) < 40:
            if isinstance(value, list) and all(isinstance(v, str) for v in value):
                value = "\n".join(value)
            fields[str(key)] = (value if isinstance(value, str) else json.dumps(value, ensure_ascii=False))[:900]
    return {"t": "row", "i": index, "site": finding.site, "status": finding.effective_status.value, "label": label,
            "explain": explanation, "url": finding.url, "cat": finding.category, "conf": finding.confidence,
            "err": (finding.error or "")[:240], "src": finding.source, "fields": fields,
            "decision": (finding.extra.get("_analyst_review") or {}).get("decision"), "note": (finding.extra.get("_analyst_review") or {}).get("note", ""),
            "evidence": finding.extra.get("_evidence") or [], "query": finding.query, "info": finding.category in ("analysis", "dorks")}


def main(address):
    connection = Client(address, authkey=bytes.fromhex(os.environ.pop("CGUI_KEY")))
    lock = threading.Lock()

    def send(event, **data):
        with lock:
            connection.send({"t": event, **data})

    options = connection.recv()
    try:
        use_engine(os.environ["CGUI_ENGINE"])
        from consensus_osint.cli import Scanner, build_parser
        from consensus_osint.core import scan_control
        from consensus_osint.core.console import Printer
        from consensus_osint.core.models import QueryType
        from consensus_osint.core.presentation import assessment
        from consensus_osint.core.reports import save_report
        saved = None
        if options.get("case"):
            import cases
            stored, saved = cases.load(options["case"])
            options.update(stored)
        decoded_responses()
        telegram_identity()
        if options.get("tor"):
            only_loopback()
    except Exception:  # noqa: BLE001
        if options.get("case"):  # bozuk vaka dosyası motor arızası değildir
            send("failed", text="Vaka açılamadı: " + traceback.format_exc().strip().splitlines()[-1][:300])
        else:
            send("engine_failed", text=traceback.format_exc()[-1500:])
        return 1

    class Bridge(Printer):
        def __init__(self):
            super().__init__(quiet=True, color=False, animate=False, stream=sys.stderr)

        def __call__(self, finding):
            super().__call__(finding)
            with lock:
                connection.send(row(finding, assessment))

        def start_progress(self, total, label):
            send("total", n=total)

        def message(self, text, style="", *, always=False):
            if text.strip():
                send("log", text=text.strip())

        def warn(self, text):
            send("log", text=text.strip(), warn=True)

    scope = None
    if options.get("platforms") or options.get("category"):
        import catalog
        scope, adult = catalog.resolve(set(options.get("platforms") or ()), options.get("category"), options.get("wide"))
        options["nsfw"] = options.get("nsfw") or adult

    class ScopedScanner(Scanner):
        """Yalnızca seçilen platformların kontrollerini çalıştırır; diğer sitelere istek gitmez."""

        def sites_db(self):
            fresh = self.db is None
            db = super().sites_db()
            if fresh and (options.get("wide") or any(i.startswith("genis-") for i in scope or ())):
                import catalog
                catalog.extend(db)
                self.site_index = {s.id: s for s in db.sites}
            return db

        def _scoped(self, select, *args, **kwargs):
            marker, self.args.site = self.args.site, None
            try:
                items = select(*args, **kwargs)
            finally:
                self.args.site = marker
            return items if scope is None else [item for item in items if item.id in scope]

        def select_sites(self, *args, **kwargs):
            return self._scoped(super().select_sites, *args, **kwargs)

        def select_modules(self, *args, **kwargs):
            return self._scoped(super().select_modules, *args, **kwargs)

        def _collect(self, finding):
            if scope is None or finding.category != "dorks":
                super()._collect(finding)

    names = {"username": "user", "email": "email", "phone": "phone"}
    shared = {"summary": None, "case": None}

    def persist():
        """Kaydedilmiş vakada her değişiklik kendiliğinden saklanır."""
        if shared["case"]:
            import cases
            send("case_saved", case=cases.save(shared["case"]["id"], shared["case"]["name"], {k: options.get(k) for k in ("query", "kind", "tor")}, shared["summary"]))

    def keep_evidence(index, page):
        import cases
        finding = shared["summary"].findings[index]
        if page is None:  # Tor kipinde tarayıcı penceresi yok; sayfa vekil üzerinden okunur
            import enrich

            async def fetch():
                fetcher = enrich.Fetcher(proxy)
                try:
                    return await fetcher.get(finding.url, enrich.PAGE_LIMIT)
                finally:
                    await fetcher.close()
            try:
                status, url, body = asyncio.run(fetch())
            except OSError as exc:
                raise ValueError("Tor üzerinden ulaşılamadı. Tor açık mı ve 9050 kapısını kullanıyor mu, denetle.") from exc
            if status != 200 or not body:
                raise ValueError(f"Sayfa alınamadı (yanıt {status}). Bot koruması varsa adresi Tor Browser'da açıp elle geçmelisin.")
            page = {"url": url, "title": "", "html": body.decode("utf-8", "replace"), "png": None, "method": "Tor üzerinden istek, ekran görüntüsü yok"}
        record = cases.store_evidence(shared["case"]["id"], {**page, "requested": finding.url})
        finding.extra.setdefault("_evidence", []).append(record)
        finding.extra["saved_evidence"] = [cases.report_line(r) for r in finding.extra["_evidence"]]
        persist()
        with lock:
            connection.send({**row(finding, assessment, index), "t": "evidence"})

    proxy = TOR_PROXY if options.get("tor") else None

    def look_up(index):
        import enrich
        try:
            result = enrich.archive(shared["summary"].findings[index].url, proxy)
        except Exception as exc:  # noqa: BLE001
            result = {"error": f"Arşiv araması tamamlanamadı: {type(exc).__name__}"}
        send("archive", i=index, **result)

    def add(kind, site, url, status, fields, confidence=None, error=None):
        """Motorun dışındaki telefon kaynaklarını da rapora ve incelemeye giren bir bulgu yapar."""
        from consensus_osint.core.models import Finding
        if status == "found" and kind == "web-page":
            fields = {**fields, "_weak_rule": True}  # kullanıcı onaylayana dek "İncele"
        return Finding(options["query"], "phone", site, f"phone-{kind}", status, url=url, category="phone-listing", source=kind,
                       confidence=confidence, extra=fields, error=error)

    def places():
        import phonecard
        result = phonecard.businesses(options["query"], proxy)
        if result.get("error"):
            return [add("osm", "OpenStreetMap", None, "error", {}, error=result["error"])]
        return [add("osm", "OpenStreetMap: " + p["name"], p["url"], "found", p["fields"], 0.8) for p in result["places"]] or [
            add("osm", "OpenStreetMap", None, "not_found", {})]

    def key_directories():
        """E-postayı açık anahtar ve araştırmacı dizinlerinde arar; sonuçlar olağan bulgular gibi incelenir."""
        import emailkeys
        from consensus_osint.core.models import Finding
        out = []
        for r in emailkeys.search(options["query"], proxy):
            fields = {**r.get("fields", {}), **({"_weak_rule": True} if r.get("weak") else {})}
            out.append(Finding(options["query"], "email", r["site"], "email-directory-" + re.sub(r"\W+", "-", r["site"].lower()), r["status"], url=r.get("url"),
                               category="profile", source="email-directory", confidence=(0.4 if r.get("weak") else 0.8) if fields else None,
                               extra=fields, error=r.get("error")))
        return out

    def compare(summary):
        """Karşılaştırma ek bilgidir; hatası taramayı veya vakayı bozmasın."""
        import insight
        try:
            return insight.analyze(summary.findings)
        except Exception as exc:  # noqa: BLE001
            send("log", text=f"Karşılaştırma yapılamadı: {type(exc).__name__}: {exc}", warn=True)
            return None

    def read_page(url, html):
        import phonecard
        try:
            result = phonecard.read_page(html, url, options["query"])
        except Exception as exc:  # noqa: BLE001
            result = {"error": f"Sayfa okunamadı: {type(exc).__name__}"}
        if result.get("error"):
            send("page", error=result["error"])
            return
        findings = shared["summary"].findings
        if any(f.source == "web-page" and f.url == url for f in findings):
            send("page", error="Bu sayfanın bilgisi zaten eklendi.")
            return
        findings.append(add("web-page", result["host"], url, "found", result["fields"], 0.4))
        with lock:
            connection.send(row(findings[-1], assessment, len(findings) - 1))
        send("page", i=len(findings) - 1)
        persist()

    async def scan():
        control = scan_control.ScanControl()
        scan_control._active.set(control)
        loop, task = asyncio.get_running_loop(), asyncio.current_task()

        def listen():
            while True:
                try:
                    command = connection.recv()
                except (EOFError, OSError):
                    os._exit(0)  # arayüz kapandı
                name = command["c"]
                if name == "stop" and shared["summary"] is None:
                    loop.call_soon_threadsafe(task.cancel)
                elif name in ("pause", "resume") and shared["summary"] is None:
                    loop.call_soon_threadsafe(getattr(control, name))
                elif name == "review" and shared["summary"] is not None:
                    try:
                        finding = shared["summary"].findings[int(command["i"])]
                        finding.extra["_analyst_review"] = {"decision": command["decision"], "note": command["note"]}
                        send("insight", data=compare(shared["summary"]))
                        persist()
                    except (IndexError, ValueError):
                        pass
                    except OSError as exc:
                        send("case_failed", text=f"Vaka kaydedilemedi: {exc}")
                elif name == "save_case" and shared["summary"] is not None:
                    before = shared["case"]
                    shared["case"] = {"id": command["id"], "name": command["name"]}
                    try:
                        persist()
                    except Exception as exc:  # noqa: BLE001
                        shared["case"] = before
                        send("case_failed", text=f"Vaka kaydedilemedi: {exc}")
                elif name == "evidence" and shared["summary"] is not None:
                    try:
                        keep_evidence(int(command["i"]), command["page"])
                    except Exception as exc:  # noqa: BLE001
                        send("evidence_failed", i=command["i"], text=str(exc) or type(exc).__name__)
                elif name == "quit":
                    os._exit(0)  # sıradaki kayıtlar bitti
                elif name == "archive" and shared["summary"] is not None:
                    threading.Thread(target=look_up, args=(command["i"],), daemon=True).start()
                elif name == "page" and shared["summary"] is not None:
                    read_page(command["url"], command["html"])
                elif name == "export":
                    try:
                        if shared["summary"] is None:
                            raise RuntimeError("Tarama henüz bitmedi")
                        import i18n
                        summary, missing = i18n.for_report(shared["summary"], command.get("lang")), 0
                        if command["fmt"] == "pdf":
                            path, missing = save_pdf(save_report, summary, command["path"], command["all"])
                        else:
                            path = save_report(summary, command["path"], command["fmt"], include_all=command["all"])
                        send("exported", path=str(path), missing=missing)
                    except Exception as exc:  # noqa: BLE001
                        send("export_failed", text=str(exc))

        threading.Thread(target=listen, daemon=True).start()
        if options.get("case"):
            import cases
            summary, case = saved, cases.meta(options["case"])
            compared = compare(summary)
            send("started", kind=options["kind"])
            broken = 0
            for index, finding in enumerate(summary.findings):
                event = row(finding, assessment, index)
                event["evidence"] = [dict(record) for record in event["evidence"]]
                for record in event["evidence"]:
                    record["intact"] = cases.verify(options["case"], record)
                    broken += not record["intact"]
                with lock:
                    connection.send(event)
            shared["case"], shared["summary"] = {"id": case["id"], "name": case["name"]}, summary
            send("insight", data=compared)
            send("done", stopped=False, case=case, broken=broken)
            return
        kind = options["kind"]
        if kind == "auto":
            kind = QueryType.detect(options["query"]).value
        try:
            args = build_parser().parse_args(build_arguments(options, names[kind]))
        except SystemExit as exc:
            raise ValueError("Tarama seçenekleri geçersiz") from exc
        if scope is not None and kind == "phone":
            args.site = "yalnizca-secilen-platform"  # genel telefon servislerini dışarıda bırakır
        send("started", kind=kind)
        scanner, stopped = ScopedScanner(args, Bridge()), False
        try:
            try:
                summary = await scanner.run([(q, kind) for q in options.get("queries") or [options["query"]]])
            except asyncio.CancelledError:
                stopped, summary = True, scanner.partial_summary()
        finally:
            await scanner.close()
        if options.get("deep") and kind == "username" and not stopped:
            import enrich
            try:
                send("deep", **await enrich.deepen(summary.findings, proxy, lambda done, total: send("deep_step", done=done, total=total)))
            except asyncio.CancelledError:
                stopped = True
        if kind == "phone" and scope is None and not stopped and options["query"].startswith("+"):
            send("step", text="İşletme kaydı aranıyor.")
            try:
                summary.findings += await loop.run_in_executor(None, places)
            except asyncio.CancelledError:
                stopped = True
        if kind == "email" and scope is None and not stopped:
            send("step", text="Anahtar ve araştırmacı dizinlerine bakılıyor.")
            try:
                summary.findings += await loop.run_in_executor(None, key_directories)
            except asyncio.CancelledError:
                stopped = True
        # Son değerlendirme satır etiketlerini ve yinelenenleri değiştirebilir.
        send("reset")
        if scope is not None:
            summary.findings = [f for f in summary.findings if f.category != "dorks"]
        compared = compare(summary)
        for index, finding in enumerate(summary.findings):
            with lock:
                connection.send(row(finding, assessment, index))
        shared["summary"] = summary
        send("insight", data=compared)
        send("done", stopped=stopped)

    try:
        asyncio.run(scan())
    except Exception as exc:  # noqa: BLE001
        send("failed", text=f"{type(exc).__name__}: {exc}")
        return 1
    threading.Event().wait()  # rapor kaydetme istekleri için açık kalır; arayüz kapanınca çıkar
