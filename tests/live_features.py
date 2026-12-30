"""Paketlenmiş EXE'nin tarama işlemiyle özellik testleri: live_features.py pause|recursive|verify|nsfw|tor|tor-email|tor-phone|notor"""
import os, select, socket, struct, subprocess, sys, tempfile, threading, time
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
os.environ["CGUI_HOME"] = tempfile.mkdtemp(prefix="cgui-")
sys.path.insert(0, str(ROOT / "app"))
import main as app, paths  # noqa: E402

EXE = ROOT / os.environ.get("CGUI_DIST", "dist") / "BeginnerOSINT" / "BeginnerOSINT.exe"
if "src" in sys.argv:  # venv python.exe yalnızca başlatıcıdır; PID izlenebilsin diye asıl yorumlayıcı kullanılır
    os.environ["PYTHONPATH"] = str(ROOT / ".venv" / "Lib" / "site-packages")
    paths.self_command = lambda *a: [sys._base_executable, "-B", str(ROOT / "app" / "main.py"), *map(str, a)]
else:
    paths.self_command = lambda *a: [str(EXE), *map(str, a)]
    paths.BUNDLED_ENGINE = EXE.parent / "_internal" / "engine"
mode = sys.argv[1]
api, rows, logs, state = app.Api(), [], [], {"final": None, "total": 0}


def pump(seconds, until=lambda: False):
    end = time.time() + seconds
    while time.time() < end and not until() and not state["final"]:
        for e in api.poll()["events"]:
            if e["t"] == "row" and (not state.get("reset") or e["src"] == "osm"): rows.append(e)
            elif e["t"] == "log": logs.append(e["text"])
            elif e["t"] == "total": state["total"] += e["n"]
            elif e["t"] == "reset": state["reset"] = True
            elif e["t"] in ("done", "failed", "engine_failed"): state["final"] = e
        time.sleep(.1)


def finish(ok, *info):
    print(*info); print("BAŞARILI" if ok else "BAŞARISIZ", mode); api._end_worker(); sys.stdout.flush(); os._exit(0 if ok else 1)


def begin(query, **options):
    api.accept_terms(); assert api.start({"query": query, "fast": True, "concurrency": 60, "deep": True, **options}) == {"ok": True}


if mode == "pause":
    begin("octocat"); pump(40, lambda: len(rows) >= 25); api.pause(); pump(18)
    at = len(rows); pump(8); still = len(rows); api.resume(); pump(20, lambda: len(rows) > still + 20)
    after = len(rows); api.pause(); pump(1); api.stop(); pump(20)
    finish(at == still and after > still and state["final"] and state["final"].get("stopped"), "duraklatınca", at, "->", still, "sürdürünce", after, "duraklatılmışken durdurma", state["final"])
if mode == "recursive":
    begin("octocat", recursive=True); pump(105, lambda: sum(r["query"] != "octocat" for r in rows) > 15)
    print([l for l in logs if "pivot" in l][:3]); api.stop(); pump(8)
    finish(any(r["query"] != "octocat" for r in rows), "toplam plan", state["total"], Counter(r["query"] for r in rows))

if mode in ("verify", "nsfw"):
    begin("octocat", **{mode: True}); pump(95); done = bool(state["final"])
    if not done: api.stop(); pump(8)
    text = Counter(k for r in rows for k in ("Negative control passed", "Negative control inconclusive", "Not verified") if k in r["explain"])
    text["Failed control"] = sum(r["label"] == "Failed control" for r in rows)
    finish(state["final"] and state["final"]["t"] == "done" and len(rows) > 100 and (mode == "nsfw" or text["Negative control passed"] > 0),
           "kendiliğinden bitti:", done, "satır", len(rows), Counter(r["status"] for r in rows), "sınama:", dict(text), "kategoriler:", Counter(r["cat"] for r in rows if "adult" in r["cat"].lower() or "nsfw" in r["cat"].lower()))

seen, lock, addresses = Counter(), threading.Lock(), set()
CATALOGUE = "".join((paths.BUNDLED_ENGINE / "consensus_osint" / "data" / f).read_text(encoding="utf-8") for f in ("sites.json", "sites_wmn.json", "rules.json"))


def exact(s, n):
    data = b""
    while len(data) < n:
        part = s.recv(n - len(data))
        if not part: raise OSError
        data += part
    return data


def serve(c):
    up = None
    try:
        c.settimeout(20); hello = exact(c, 2)
        if hello[0] != 5:  # SOCKS yerine düz HTTP konuşan modül; istek dışarı çıkmaz
            with lock: seen["SOCKS olmayan"] += 1
            return
        exact(c, hello[1]); c.sendall(b"\5\0")
        kind = exact(c, 4)[3]
        host = socket.inet_ntoa(exact(c, 4)) if kind == 1 else exact(c, exact(c, 1)[0]).decode() if kind == 3 else socket.inet_ntop(socket.AF_INET6, exact(c, 16))
        port = struct.unpack(">H", exact(c, 2))[0]
        try: socket.inet_aton(host); literal = True
        except OSError: literal = ":" in host
        with lock:
            seen["IP" if literal else "alan adı"] += 1
            if literal: addresses.add(host)
        up = socket.create_connection((host, port), 10); c.sendall(b"\5\0\0\1\0\0\0\0\0\0")
        while True:
            ready = select.select([c, up], [], [], 25)[0]
            if not ready: break
            for s in ready:
                data = s.recv(65536)
                if not data: return
                (up if s is c else c).sendall(data)
    except OSError: pass
    finally:
        c.close(); up and up.close()


if mode != "notor":
    srv = socket.create_server(("127.0.0.1", 9050)); srv.listen(256)
    def loop():
        while True: threading.Thread(target=serve, args=(srv.accept()[0],), daemon=True).start()
    threading.Thread(target=loop, daemon=True).start()
direct = Counter()


def watch():
    while True:
        p = api._process
        if p:
            for line in subprocess.run(["netstat", "-ano"], capture_output=True, text=True, creationflags=0x08000000).stdout.splitlines():
                f = line.split()
                if len(f) >= 4 and f[-1] == str(p.pid):
                    if f[0] == "TCP" and not f[2].startswith(("127.0.0.1", "0.0.0.0", "[::")): direct[f[2]] += 1
                    elif f[0] == "UDP": direct["UDP " + f[1]] += 1
        time.sleep(.4)


threading.Thread(target=watch, daemon=True).start()
begin({"tor-email": "test@example.com", "tor-phone": "+90 312 331 60 88"}.get(mode, "octocat"), tor=True); pump(80)
if not state["final"]: api.stop(); pump(10)
found = Counter(r["status"] for r in rows)
leaked = {a for a in addresses if f"//{a}" not in CATALOGUE}  # katalogda IP ile kayıtlı siteler DNS sızıntısı değildir
info = ("IP adresleri:", addresses, "katalogda olmayan:", leaked, "vekil:", dict(seen), "doğrudan:", dict(direct.most_common(8)), "sonuç:", dict(found), "son:", state["final"], "örnek hata:", Counter(r["err"][:90] for r in rows if r["err"]).most_common(3),
        "dns:", [r["fields"] for r in rows if r["info"]][:1], "osm:", [(r["status"], r["err"]) for r in rows if r["src"] == "osm"])
finish((mode != "tor-phone" or any(r["src"] == "osm" and r["status"] == "found" for r in rows)) and not direct and (mode == "notor" or bool(seen) and not leaked) and (mode != "notor" or not found["found"]), *info)
