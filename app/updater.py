"""Consensus motorunun PyPI üzerinden doğrulanmış, geri alınabilir güncellenmesi.

Sıra: sürüm bilgisi -> indirme -> SHA-256 -> güvenli açma -> bağımlılık denetimi ->
ayrı işlemde deneme -> etkinleştirme. Bir adım başarısız olursa etkin motor değişmez.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import urllib.request
import uuid
import zipfile
from email.parser import Parser
from importlib import metadata
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

from packaging.requirements import Requirement

import paths

INDEX = "https://pypi.org/pypi/consensus-osint/json"
MAX_META, MAX_WHEEL, MAX_UNPACKED = 4 << 20, 128 << 20, 512 << 20
EXTRAS = ("", "modules", "pdf")
_lock = threading.Lock()


class UpdateError(Exception):
    pass


class NeedsRebuild(UpdateError):
    """Yeni motor, EXE içindekinden farklı kütüphane sürümleri istiyor."""


def parse_version(text):
    if not isinstance(text, str) or not re.fullmatch(r"\d{1,6}\.\d{1,6}\.\d{1,6}", text):
        raise UpdateError("Geçersiz sürüm numarası")
    return tuple(map(int, text.split(".")))


def engine_version(folder):
    text = (Path(folder) / "consensus_osint" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__ = "([\d.]+)"', text, re.M)
    if not match:
        raise UpdateError("Motor sürümü okunamadı")
    parse_version(match[1])
    return match[1]


def active_engine():
    """(klasör, sürüm). İndirilen motor eksikse veya gömülüden eskiyse gömülü motor kullanılır."""
    bundled = engine_version(paths.BUNDLED_ENGINE)
    chosen = paths.load_state()["active"]
    try:
        if chosen and parse_version(chosen) > parse_version(bundled):
            folder = paths.VERSIONS / chosen
            if engine_version(folder) == chosen:
                return folder, chosen
    except (OSError, UpdateError):
        pass
    return paths.BUNDLED_ENGINE, bundled


class _HTTPSOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlparse(newurl).scheme != "https":
            raise UpdateError("Güvensiz yönlendirme reddedildi")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(url, timeout):
    if urlparse(url).scheme != "https":
        raise UpdateError("İndirme HTTPS olmalı")
    request = urllib.request.Request(url, headers={"User-Agent": "beginner-osint-updater"})
    return urllib.request.build_opener(_HTTPSOnly()).open(request, timeout=timeout)


def parse_release(data):
    version = data["info"]["version"]
    parse_version(version)
    name = f"consensus_osint-{version}-py3-none-any.whl"
    for item in data["urls"]:
        if item.get("filename") == name and not item.get("yanked"):
            url, digest = item["url"], item["digests"]["sha256"]
            if urlparse(url).scheme != "https" or urlparse(url).hostname != "files.pythonhosted.org" \
                    or not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise UpdateError("İndirme bilgisi geçersiz")
            return {"version": version, "url": url, "sha256": digest}
    raise UpdateError("Yayımlanmış uygun bir motor paketi yok")


def latest():
    with _open(INDEX, 15) as response:
        raw = response.read(MAX_META + 1)
    if len(raw) > MAX_META:
        raise UpdateError("Sürüm bilgisi beklenenden büyük")
    return parse_release(json.loads(raw))


def download(release, target):
    digest, size = hashlib.sha256(), 0
    with _open(release["url"], 30) as response, open(target, "wb") as out:
        while block := response.read(1 << 18):
            size += len(block)
            if size > MAX_WHEEL:
                raise UpdateError("Paket beklenenden büyük")
            digest.update(block)
            out.write(block)
    if digest.hexdigest() != release["sha256"]:
        raise UpdateError("SHA-256 uyuşmadı; paket reddedildi")


def unpack(wheel, folder, version):
    allowed = {"consensus_osint", f"consensus_osint-{version}.dist-info"}
    with zipfile.ZipFile(wheel) as archive:
        entries = archive.infolist()
        if sum(e.file_size for e in entries) > MAX_UNPACKED:
            raise UpdateError("Paket içeriği beklenenden büyük")
        for entry in entries:
            parts = PurePosixPath(entry.filename).parts
            if not parts or parts[0] not in allowed or ".." in parts or re.search(r'[\\:]', entry.filename):
                raise UpdateError(f"Pakette beklenmeyen dosya: {entry.filename[:80]}")
        archive.extractall(folder)


def missing_requirements(folder, version):
    text = (Path(folder) / f"consensus_osint-{version}.dist-info" / "METADATA").read_text(encoding="utf-8")
    problems = []
    for line in Parser().parsestr(text, headersonly=True).get_all("Requires-Dist") or []:
        need = Requirement(line)
        if need.marker and not any(need.marker.evaluate({"extra": e}) for e in EXTRAS):
            continue
        try:
            installed = metadata.version(need.name)
        except metadata.PackageNotFoundError:
            problems.append(f"{need.name} (yok)")
            continue
        if not need.specifier.contains(installed, prereleases=True):
            problems.append(f"{need.name}{need.specifier} (programda {installed})")
    return problems


def probe(folder, version):
    """Yeni motoru ayrı işlemde yükler; ağ isteği yapmaz."""
    paths.HOME.mkdir(parents=True, exist_ok=True)
    result = paths.HOME / f"probe-{uuid.uuid4().hex}.json"
    try:
        process = subprocess.run(paths.self_command("--probe", folder, result), timeout=120,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        report = json.loads(result.read_text(encoding="utf-8")) if result.exists() else {}
        if process.returncode or report.get("version") != version or not report.get("ok"):
            raise UpdateError("Yeni motor denemeyi geçemedi: " + str(report.get("error", "yanıt yok"))[:200])
        return report
    except subprocess.TimeoutExpired as exc:
        raise UpdateError("Yeni motor denemesi zaman aşımına uğradı") from exc
    finally:
        result.unlink(missing_ok=True)


def install(release, progress=lambda text: None):
    if not _lock.acquire(blocking=False):
        raise UpdateError("Bir güncelleme zaten sürüyor")
    work = paths.VERSIONS / f"tmp-{uuid.uuid4().hex}"
    try:
        version = release["version"]
        _, current = active_engine()
        if parse_version(version) <= parse_version(current):
            raise UpdateError("Kurulu motor zaten güncel")
        target = paths.VERSIONS / version
        work.mkdir(parents=True)
        progress(f"{version} indiriliyor")
        download(release, work / "engine.whl")
        progress("Paket doğrulandı, açılıyor")
        unpack(work / "engine.whl", work / "engine", version)
        if problems := missing_requirements(work / "engine", version):
            raise NeedsRebuild("Bu motor için programın yeni sürümü gerekiyor: " + ", ".join(problems))
        progress("Yeni motor deneniyor")
        report = probe(work / "engine", version)
        if target.exists():  # yarım kalmış veya geri alınmış eski kopya
            shutil.rmtree(target)
        os.replace(work / "engine", target)
        state = paths.save_state(active=version, previous=current, skip=None)
        _prune({state["active"], state["previous"]})
        return report
    finally:
        shutil.rmtree(work, ignore_errors=True)
        _lock.release()


def _prune(keep):
    for folder in paths.VERSIONS.iterdir():
        if folder.is_dir() and re.fullmatch(r"\d+\.\d+\.\d+", folder.name) and folder.name not in keep:
            shutil.rmtree(folder, ignore_errors=True)


def rollback():
    """Önceki motora döner ve bırakılan sürümün otomatik kurulmasını engeller."""
    state = paths.load_state()
    _, current = active_engine()
    if not state["previous"] or state["previous"] == current:
        raise UpdateError("Geri dönülecek önceki sürüm yok")
    paths.save_state(active=state["previous"], previous=None, skip=current)
    return active_engine()[1]
