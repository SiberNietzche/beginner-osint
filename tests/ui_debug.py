"""Arayüzü uzaktan hata ayıklama kapısıyla açar ve verilen saniye sonunda kapatır: ui_debug.py [saniye]"""
import sys
import threading
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import webview
import main
webview.settings["REMOTE_DEBUGGING_PORT"] = 9333
seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 60
timer = threading.Timer(seconds, lambda: webview.windows[0].destroy())
timer.daemon = True
timer.start()
main.gui()
