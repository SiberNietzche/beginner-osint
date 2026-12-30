"""Arayüzün kullandığı Api ile gerçek tarama: python tests/live_scan.py SORGU [full] [stop]"""
import os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
from collections import Counter
from pathlib import Path

os.environ.setdefault("CGUI_HOME", tempfile.mkdtemp(prefix="cgui-"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import main as app  # noqa: E402

api = app.Api()
assert "error" in api.start({"query": "x"}), "koşul onayı atlanabiliyor"
api.accept_terms()
assert "error" in api.start({"query": "  "})
began = time.time()
assert api.start({"query": sys.argv[1], "fast": "full" not in sys.argv, "concurrency": 60}) == {"ok": True}
rows, final, stopped, reset = [], None, False, False
while time.time() - began < 75 and final is None:
    for e in api.poll()["events"]:
        if e["t"] == "reset":
            rows, reset = [], True
        elif e["t"] == "row":
            rows.append(e)
        elif e["t"] in ("done", "failed", "engine_failed"):
            final = e
        elif e["t"] in ("total", "started"):
            print(e)
    if "stop" in sys.argv and len(rows) > 20 and not stopped:
        stopped = api.stop()
    time.sleep(.1)
print("son:", final, "süre: %.1f" % (time.time() - began), Counter(r["status"] for r in rows), "bulunan:", [r["site"] for r in rows if r["status"] == "found"][:12])
ok = bool(final and final["t"] == "done" and reset and rows and final["stopped"] == ("stop" in sys.argv))
for fmt, ext in (app.FORMATS.items() if ok else ()):
    target = Path(os.environ["CGUI_HOME"]) / ("r" + ext)
    api._command(c="export", fmt=fmt, path=str(target), all=True)
    limit = time.time() + 25
    answer = None
    while time.time() < limit and answer is None:
        answer = next((e for e in api.poll()["events"] if e["t"].startswith("export")), None)
        time.sleep(.1)
    print(fmt, answer and answer["t"], target.exists() and target.stat().st_size)
    ok &= bool(answer and answer["t"] == "exported")
api._end_worker()
print("BAŞARILI" if ok else "BAŞARISIZ")
sys.stdout.flush(); os._exit(0 if ok else 1)
