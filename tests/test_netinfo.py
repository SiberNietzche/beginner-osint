import os, sys, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace as NS
ROOT = Path(__file__).resolve().parent.parent
os.environ["CONSENSUS_HOME"] = tempfile.mkdtemp()
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "app")]
import emailkeys  # noqa: E402
import netinfo  # noqa: E402

KEYS = ("info:1:2\npub:0D59D2B15144766A14D241C66BAF400B05C3E651:1:4096:1421581556::\nuid:Ada%20Kaya <ada@ornek.org>:1::\nuid:Ada <is@ornek.com>:1::\n"
        "pub:BACB4B5C30AC38F319EE961E2702CAEB90F8EEC5:1:4096:1347445079::r\nuid:X <xada@ornek.org>:1::\n")


class Session:
    def __init__(self, status, text):
        self.reply = NS(status_code=status, text=text, content=text.encode())

    def get(self, url, **kw):
        return self.reply


class Tests(unittest.TestCase):
    def test_parse(self):
        for text, want in (("8.8.8.8", "8.8.8.8"), ("8[.]8[.]8[.]8", "8.8.8.8"), ("https://Ornek.com/a?b", "ornek.com"), ("hxxps://ornek[.]com:8443/x", "ornek.com"),
                           ("ada@ornek.com", "ornek.com"), ("8.8.8.9/24", "8.8.8.0/24"), ("[2001:4860:4860::8888]", "2001:4860:4860::8888"), ("türkçe.com", "xn--trke-1oa7g.com"),
                           ("8.8.8.8:53", "8.8.8.8"), ("ornek.com.", "ornek.com")):
            found = netinfo.parse(text)
            self.assertEqual(found and str(found[1]), want if want != "xn--trke-1oa7g.com" else "türkçe.com".encode("idna").decode(), text)
        for bad in ("", "ada", "999.1.1.1", "a b.com", "http://", "http://[bozuk", "-a.com", "a..com", "1.2.3", "8.8.8.8/99"):
            self.assertIsNone(netinfo.parse(bad), bad)

    def test_private_addresses_are_not_sent(self):
        for text in ("192.168.1.1", "127.0.0.1", "10.0.0.0/8", "::1", "169.254.169.254", "100.64.0.1"):
            self.assertIn("error", netinfo.lookup(text, source=NS()), text)

    def test_bootstrap(self):
        boot = {"services": [[["8.0.0.0/8"], ["http://a/", "https://a/"]], [["8.8.0.0/16"], ["https://b/"]], [["2000::/3"], ["https://c/"]]]}
        import ipaddress
        ip = ipaddress.ip_network("8.8.8.8")

        def matches(key):
            block = ipaddress.ip_network(key)
            return block.prefixlen if block.version == 4 and ip.subnet_of(block) else None
        self.assertEqual(netinfo.service(boot, matches), "https://b/")
        self.assertIsNone(netinfo.service({"services": [[["kg"], ["http://a/"]]]}, lambda k: 1))  # şifresiz hizmet kullanılmaz

    def test_people_are_not_listed(self):
        card = lambda kind, name: ["vcard", [["kind", {}, "text", kind], ["fn", {}, "text", name], ["email", {}, "text", name + "@x"]]]  # noqa: E731
        rows = netinfo.read_rdap({"name": "NET", "startAddress": "8.8.8.0", "endAddress": "8.8.8.255", "events": [{"eventAction": "registration", "eventDate": "2015-01-02T0"}],
                                  "entities": [{"roles": ["registrant"], "vcardArray": card("individual", "Kişi")}, {"roles": ["registrant"], "vcardArray": card("org", "Kurum"),
                                                "entities": [{"roles": ["abuse"], "vcardArray": card("group", "abuse")}]}]})
        self.assertEqual(dict(map(tuple, rows)), {"Adres aralığı": "8.8.8.0 - 8.8.8.255", "Ağ adı": "NET", "Kayıtlı kurum": "Kurum", "Kayıt tarihi": "2015-01-02", "Kötüye kullanım adresi": "abuse@x"})

    def test_failed_source_is_not_empty(self):
        class Broken:
            def json(self, *a, **k):
                raise OSError("HTTP 502")

            def dns(self, *a):
                raise ValueError("x")
        out = netinfo.lookup("ornek.com", source=Broken())
        self.assertTrue(all("anlamına gelmez" in s["error"] for s in out["sections"]))
        out = netinfo.lookup("8.8.8.8", "socks5h://127.0.0.1:9")  # Tor kapalıysa doğrudan bağlantıya geçilmez
        self.assertTrue(all("error" in s for s in out["sections"]))

    def test_keys(self):
        keys = emailkeys.read_keys(KEYS, "Ada@ornek.org")
        self.assertEqual([(k["names"], k["others"], k["created"]) for k in keys], [(["Ada Kaya"], ["is@ornek.com"], "2015-01-18")])
        self.assertEqual(emailkeys.ubuntu(Session(200, KEYS), "ada@ornek.org")["weak"], True)
        self.assertEqual(emailkeys.ubuntu(Session(200, KEYS), "yok@ornek.org")["status"], "not_found")
        from consensus_osint.core.models import Finding
        fields = emailkeys.ubuntu(Session(200, KEYS), "ada@ornek.org")["fields"]  # motor "key" geçen alan adlarını gizler
        kept = Finding("ada@ornek.org", "email", "U", "u", "found", extra=dict(fields)).extra
        self.assertEqual(kept, fields)
        self.assertEqual((fields["pgp_created"], len(fields["pgp_fingerprint"])), ("2015-01-18", 1))
        for status, text, want in ((404, "No key found for", "not_found"), (404, "<html>nginx", "error"), (429, "", "rate_limited"), (200, "<html>", "error")):
            self.assertEqual(emailkeys.openpgp(Session(status, text), "a@b.co")["status"], want)
        self.assertEqual(emailkeys.orcid(Session(200, '{"expanded-result":null,"num-found":0}'), "a@b.co")["status"], "not_found")
        row = '{"num-found":1,"expanded-result":[{"orcid-id":"0000-0002-1825-0097","given-names":"Ada","family-names":"Kaya","institution-name":["Ü"]}]}'
        self.assertEqual(emailkeys.orcid(Session(200, row), "a@b.co")["fields"]["fullname"], "Ada Kaya")
        self.assertEqual({r["status"] for r in emailkeys.search("a@b.co", "socks5h://127.0.0.1:9")}, {"error"})


if __name__ == "__main__":
    unittest.main()
