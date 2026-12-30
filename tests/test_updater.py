import hashlib, os, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest import mock

TMP = tempfile.TemporaryDirectory()
os.environ["CGUI_HOME"] = TMP.name
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import paths, updater  # noqa: E402


def wheel(path, version="9.9.9", requires="httpx>=0.28", extra=None):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("consensus_osint/__init__.py", f'__version__ = "{version}"\n')
        z.writestr(f"consensus_osint-{version}.dist-info/METADATA", f"Metadata-Version: 2.4\nName: consensus-osint\nVersion: {version}\nRequires-Dist: {requires}\n")
        if extra:
            z.writestr(extra, "x")
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Tests(unittest.TestCase):
    def setUp(self):
        paths.STATE.unlink(missing_ok=True)
        self.file = Path(TMP.name) / "w.whl"
        self.bundled = updater.engine_version(paths.BUNDLED_ENGINE)

    def install(self, digest, version="9.9.9", probe=None):
        release = {"version": version, "url": "https://files.pythonhosted.org/x", "sha256": digest}
        with mock.patch.object(updater, "_open", lambda url, timeout: open(self.file, "rb")), \
                mock.patch.object(updater, "probe", probe or (lambda folder, v: {"ok": True})):
            return updater.install(release)

    def unchanged(self):
        self.assertEqual(updater.active_engine()[1], self.bundled)
        self.assertFalse(list(paths.VERSIONS.glob("tmp-*")))

    def test_install_and_rollback(self):
        self.install(wheel(self.file))
        self.assertEqual(updater.active_engine()[1], "9.9.9")
        self.assertEqual(updater.rollback(), self.bundled)
        self.assertEqual(paths.load_state()["skip"], "9.9.9")

    def test_bad_hash(self):
        wheel(self.file)
        with self.assertRaisesRegex(updater.UpdateError, "SHA-256"):
            self.install("0" * 64)
        self.unchanged()

    def test_unsafe_paths(self):
        for name in ("consensus_osint/../../evil.py", "evil.py", "C:/evil.py", "consensus_osint/a:b"):
            with self.subTest(name), self.assertRaises(updater.UpdateError):
                self.install(wheel(self.file, extra=name))
            self.unchanged()

    def test_dependency_needs_rebuild(self):
        for need in ("httpx>=99", "no-such-package-xyz"):
            with self.subTest(need), self.assertRaises(updater.NeedsRebuild):
                self.install(wheel(self.file, requires=need))
            self.unchanged()

    def test_failed_probe(self):
        def bad(folder, version):
            raise updater.UpdateError("deneme")
        with self.assertRaises(updater.UpdateError):
            self.install(wheel(self.file), probe=bad)
        self.unchanged()

    def test_older_and_metadata(self):
        with self.assertRaises(updater.UpdateError):
            self.install(wheel(self.file, "0.0.1"), "0.0.1")
        good = {"info": {"version": "1.2.3"}, "urls": [{"filename": "consensus_osint-1.2.3-py3-none-any.whl", "yanked": False,
                "url": "https://files.pythonhosted.org/a", "digests": {"sha256": "a" * 64}}]}
        self.assertEqual(updater.parse_release(good)["version"], "1.2.3")
        good["urls"][0]["url"] = "https://evil.example/a"
        with self.assertRaises(updater.UpdateError):
            updater.parse_release(good)
        with self.assertRaises(updater.UpdateError):
            updater._open("http://pypi.org", 1)

    def test_broken_state(self):
        paths.HOME.mkdir(exist_ok=True)
        paths.STATE.write_text("{bozuk")
        self.assertEqual(updater.active_engine()[1], self.bundled)


if __name__ == "__main__":
    unittest.main()
