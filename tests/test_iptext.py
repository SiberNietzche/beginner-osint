import os, sys, tempfile, time, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
os.environ["CONSENSUS_HOME"] = tempfile.mkdtemp()
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "app")]
import iptext  # noqa: E402

GMAIL = """İleti Kimliği\t<a@ornek.com>
SPF:\tPASS

Delivered-To: ben@gmail.com
Received: by 2002:a05:6a10:1234:b0:1:2:3 with SMTP id a1csp1;
        Mon, 28 Dec 2026 02:00:05 -0800 (PST)
Authentication-Results: mx.google.com;
       dkim=pass header.i=@ornek.com; spf=softfail smtp.mailfrom=a@baska.com; dmarc=fail
Return-Path: <a@baska.com>
Received: from mail.ornek.com (mail.ornek.com. [93.184.216.34])
        by mx.google.com with ESMTPS id x1
        for <ben@gmail.com>;
        Mon, 28 Dec 2026 02:00:04 -0800 (PST)
Received: from [192.168.1.20] (dsl-5.isp.com.tr [88.230.10.20])
\t(Authenticated sender: a@ornek.com)
\tby mail.ornek.com (Postfix) with ESMTPSA id 5; Mon, 28 Dec 2026 10:00:01 +0000 (UTC)
From: "Ada" <a@ornek.com>
Reply-To: x@dolandirici.net
Subject: 1.1.1.1

Gövdede 9.9.9.9 geçiyor
"""
OUTLOOK = """Received: from AM0.eurprd01.prod.outlook.com (2603:10a6:1::5) by DB1.eurprd01.prod.outlook.com with HTTPS; Mon, 28 Dec 2026 10:00:05 +0000
Received: from mail-ed1-f41.google.com (209.85.208.41) by AM5.mail.protection.outlook.com (10.1.1.1) with Microsoft SMTP Server; Mon, 28 Dec 2026 10:00:04 +0000
Received: by mail-ed1-f41.google.com with SMTP id 4so1; Mon, 28 Dec 2026 02:00:03 -0800 (PST)
From: a@gmail.com
"""


def section(result, title):
    return next(s for s in result["sections"] if s["title"].startswith(title))


class Tests(unittest.TestCase):
    def test_gmail(self):
        r = iptext.read(GMAIL)
        self.assertEqual((r["kind"], r["ips"]), ("mail", ["93.184.216.34", "88.230.10.20"]))  # konu ve gövdedeki adresler alınmaz
        rows = dict(section(r, "Bulunan")["rows"])
        self.assertEqual((rows["Postayı teslim eden adres"], rows["Zincirdeki ilk adres"]), ("93.184.216.34, mail.ornek.com", "88.230.10.20, dsl-5.isp.com.tr"))
        text = str(section(r, "Güvenlik")["rows"])
        for part in ("DKIM', 'geçti", "SPF denetimi geçmedi", "DMARC denetimi geçmedi", "yanıt dolandirici.net", "teknik gönderen (baska.com)"):
            self.assertIn(part, text)
        self.assertNotIn("geriye", text)
        self.assertEqual(iptext.read(GMAIL.replace("\n        ", "\n").replace("\n       ", "\n").replace("\n\t", "\n").replace("\n", "\r\n"))["ips"], r["ips"])

    def test_hidden_sender(self):
        r = iptext.read(OUTLOOK)
        found = section(r, "Bulunan")
        self.assertEqual(found["rows"], [["Postayı teslim eden adres", "209.85.208.41, mail-ed1-f41.google.com"]])
        self.assertIn("gizlemiş", found["note"])

    def test_originating_ip_and_forgery(self):
        r = iptext.read("X-Originating-IP: [88.230.10.21]\n" + GMAIL.split("\n\n", 1)[1])
        self.assertIn("88.230.10.21", section(r, "Bulunan")["rows"][0][1])
        self.assertIn("uydurmuş", section(r, "Bulunan")["note"])
        fake = "Received: from mx.google.com (unknown [88.230.10.22]) by mx.google.com with ESMTP; Mon, 28 Dec 2026 10:00:00 +0000\n" \
               "Received: from a.b.com (a.b.com [8.8.4.4]) by c.d.com; Tue, 29 Dec 2026 10:00:00 +0000\n"
        r = iptext.read(fake)  # kendini alıcının sunucusu gibi tanıtan bağlantı iç aktarım sayılmaz
        self.assertIn("88.230.10.22", dict(section(r, "Bulunan")["rows"])["Postayı teslim eden adres"])
        self.assertIn("geriye", str(section(r, "Güvenlik")))

    def test_text(self):
        log = ('88.230.10.20 - - "GET http://8.8.8.8/x" "Chrome/120.0.0.0"\n88.230.10.20:443 12:34:56 aa:bb:cc:dd:ee:ff\n192.168.1.5 -> 1[.]1[.]1[.]1, 999.1.1.1 v1.2.3.4.5\n'
               "[2001:4860:4860::8888]:53 ::ffff:8.8.8.8 std::vector")
        r = iptext.read(log)
        self.assertEqual(r["ips"], ["88.230.10.20", "8.8.8.8", "1.1.1.1", "2001:4860:4860::8888"])
        self.assertEqual(section(r, "İnternet")["rows"][0], ["88.230.10.20", "2 kez, satır 1 - 2"])
        self.assertEqual(section(r, "Yerel")["list"], ["192.168.1.5"])
        for bad in ("", "  ", "merhaba 12:30", "Kimden: ada\nmerhaba", "x" * (iptext.LIMIT + 1)):
            self.assertIn("error", iptext.read(bad))

    def test_strange_input(self):
        for text in ("Received:", "Received: from", "Received: from x by", "Received: ;;;", "Received: from (((( by [ ; 99", "Received: from [::] ([]) by ; x", "Received: from a (b [1.2.3]) by c"):
            self.assertEqual(iptext.read(text)["kind"], "mail", text)

    def test_large_input_is_fast(self):
        began = time.time()
        for text in ("1.2.3." * 480_000, "a:" * 1_400_000, "88.230.10.20 GET /\n" * 140_000, "Received: from " + "(" * 200_000, "Received: from a " + "x " * 200_000):
            iptext.read(text)
        self.assertLess(time.time() - began, 20)


if __name__ == "__main__":
    unittest.main()
