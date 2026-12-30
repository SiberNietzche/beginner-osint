"""Sanal ortamdaki motoru engine/ klasörüne kopyalar (yalnızca bu projedeki kopyayı yeniler)."""
import shutil
from importlib import metadata
from pathlib import Path

root = Path(__file__).resolve().parent.parent
version = metadata.version("consensus-osint")
site = root / ".venv" / "Lib" / "site-packages"
target = root / "engine"
if target.exists():
    shutil.rmtree(target)
for name in ("consensus_osint", f"consensus_osint-{version}.dist-info"):
    shutil.copytree(site / name, target / name, ignore=shutil.ignore_patterns("__pycache__"))
print("Motor", version)
