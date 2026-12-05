"""Planalto adapter: pages declare no charset, and a few are saved as UTF-16
with a byte-order mark (Lei 11.340/2006). No network: fetch is patched with
fixtures shaped like the real responses."""
import codecs
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_donna import DonnaCase  # noqa: E402
import donna  # noqa: E402

WORK = ("br", "2099", "lei", "2")
EXPR = "br/2099/lei/2@consolidated:pt-BR"
CFG = {"source": donna.planalto_acquire, "url": "fixture://planalto",
       "title": "Lei Fixture - Lei n.º 2/2099", "aliases": "LFX"}
PAGE = """<html><body>
<p>LEI Nº 2, DE 1º DE JANEIRO DE 2099.</p>
<p>Art. 1º Esta Lei cria mecanismos para coibir a violência doméstica.</p>
<p>Art. 2º São formas de violência, entre outras:</p>
<p>I - a violência física;</p>
<p>II - a violência psicológica.</p>
<p>Art. 2º-A. O juiz poderá aplicar medidas protetivas de urgência.</p>
<p>Art. 3º Esta Lei entra em vigor na data de sua publicação.</p>
<p>Brasília, 1º de janeiro de 2099.</p>
</body></html>"""
# as served: UTF-16 LE with BOM, then the front-end's single-byte padding
UTF16_AS_SERVED = codecs.BOM_UTF16_LE + PAGE.encode("utf-16-le") + b" " * 1559

def acquire(raw):
    with mock.patch.object(donna, "fetch", return_value=raw):
        return donna.planalto_acquire(CFG, "consolidated")["fragments"]

class TestPlanaltoCharset(DonnaCase):
    def test_utf16_page_ingests_and_quotes(self):
        for p in (mock.patch.object(donna, "fetch", return_value=UTF16_AS_SERVED),
                  mock.patch.dict(donna.WORKS, {WORK: CFG})):
            p.start()
            self.addCleanup(p.stop)
        donna.ingest(self.con, "br/2099/lei/2")
        numbers = [r[0] for r in self.con.execute(
            "SELECT number FROM fragments WHERE expression_id = ? ORDER BY ord",
            (EXPR,))]
        self.assertEqual(numbers, ["1", "2", "2-A", "3"])
        ok = donna.q_quote(self.con, EXPR + "#art-2", "II - a violência psicológica.")
        bad = donna.q_quote(self.con, EXPR + "#art-2", "II - a violência patrimonial.")
        self.assertTrue(ok["verified"])
        self.assertFalse(bad["verified"])
        # the padding after </html> must not reach the last article
        self.assertEqual(donna.q_text(self.con, EXPR + "#art-3")["text"],
                         "Art. 3º Esta Lei entra em vigor na data de sua publicação.")

    def test_bom_decides_and_windows_1252_stays_the_default(self):
        want = acquire(PAGE.encode("windows-1252"))
        self.assertEqual([f["number"] for f in want], ["1", "2", "2-A", "3"])
        self.assertIn("violência doméstica", want[0]["text"])
        for raw in (UTF16_AS_SERVED,
                    codecs.BOM_UTF16_BE + PAGE.encode("utf-16-be"),
                    codecs.BOM_UTF8 + PAGE.encode("utf-8")):
            self.assertEqual(acquire(raw), want, raw[:3])

if __name__ == "__main__":
    unittest.main()
