"""Ortak yollar ve kalıcı durum. Kurulu Consensus programına ve ~/.consensus klasörüne dokunmaz."""
import json
import os
import sys
import uuid
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
RESOURCES = Path(sys._MEIPASS) if FROZEN else Path(__file__).resolve().parent.parent
UI = RESOURCES / "ui" if FROZEN else RESOURCES / "app" / "ui"
WIDE = RESOURCES / "wide.json" if FROZEN else RESOURCES / "app" / "wide.json"
BUNDLED_ENGINE = RESOURCES / "engine"


def _home():
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ConsensusGUI"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "BeginnerOSINT"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "BeginnerOSINT"


HOME = Path(os.environ.get("CGUI_HOME") or _home())
VERSIONS = HOME / "engines"
STATE = HOME / "state.json"
DEFAULTS = {"active": None, "previous": None, "skip": None, "auto": False, "terms": False, "lang": None}


def load_state():
    try:
        data = json.loads(STATE.read_text(encoding="utf-8"))
        return {**DEFAULTS, **{k: v for k, v in data.items() if k in DEFAULTS}}
    except (OSError, ValueError, AttributeError):
        return dict(DEFAULTS)


def save_state(**changes):
    state = {**load_state(), **changes}
    HOME.mkdir(parents=True, exist_ok=True)
    temporary = STATE.with_name(f"state.{uuid.uuid4().hex}.tmp")
    temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
    temporary.replace(STATE)
    return state


def self_command(*arguments):
    """Bu programı başka bir kipte yeniden çalıştıran komut (EXE veya geliştirme)."""
    prefix = [sys.executable] if FROZEN else [sys.executable, str(Path(__file__).with_name("main.py"))]
    return [*prefix, *map(str, arguments)]
