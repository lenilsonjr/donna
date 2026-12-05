"""Brazilian codes with 1 000+ articles print the thousands dot in the
article number ("Art. 1.694."): Planalto adapter and resolve. No network:
fetch is patched with an HTML fixture shaped like the real pages
(windows-1252, no charset)."""
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_donna import DonnaCase  # noqa: E402
import donna  # noqa: E402

WORK = ("br", "2099", "lei", "1")
EXPR = "br/2099/lei/1@consolidated:pt-BR"
CFG = {"source": donna.planalto_acquire, "url": "fixture://planalto",
       "title": "Código Fixture - Lei n.º 1/2099", "aliases": "CFX"}
PAGE = """<html><body>
<p>LEI N<sup>o</sup> 1, DE 1<sup>o</sup> DE JANEIRO DE 2099.</p>
<p>Art. 998. As despesas correm por conta do devedor.</p>
<p>Art. 999. As modificações dependem do consentimento de todos os sócios.</p>
<p>Art. 1.000. A sociedade que instituir filial deverá inscrevê-la.</p>
<p>Parágrafo único. A inscrição será averbada na sede.</p>
<p>Art. 1.000-A. Aplica-se o disposto no art. 1.000 às agências.</p>
<p>Art. 1.001. As obrigações dos sócios começam com o contrato.</p>
<p>Brasília, 1<sup>o</sup> de janeiro de 2099.</p>
</body></html>""".encode("windows-1252")

class TestPlanaltoThousandsDot(DonnaCase):
    def setUp(self):
        super().setUp()
        for p in (mock.patch.object(donna, "fetch", return_value=PAGE),
                  mock.patch.dict(donna.WORKS, {WORK: CFG})):
            p.start()
            self.addCleanup(p.stop)
        donna.ingest(self.con, "br/2099/lei/1")

    def test_dotted_headings_are_whole_article_numbers(self):
        numbers = [r[0] for r in self.con.execute(
            "SELECT number FROM fragments WHERE expression_id = ? ORDER BY ord",
            (EXPR,))]
        self.assertEqual(numbers, ["998", "999", "1000", "1000-A", "1001"])
        checks = json.loads(self.con.execute(
            "SELECT checks_json FROM attestations WHERE expression_id = ?",
            (EXPR,)).fetchone()[0])
        self.assertEqual(checks["numbering_gaps"], [])
        self.assertEqual(checks["quoted_headers_skipped"], 0)

    def test_id_drops_the_dot_and_text_keeps_it(self):
        fid = EXPR + "#art-1000"
        text = donna.q_text(self.con, fid)["text"]
        self.assertTrue(text.startswith("Art. 1.000. A sociedade"))
        self.assertIn("Parágrafo único.", text)
        self.assertNotIn("Art. 1.000-A.", text)
        ok = donna.q_quote(self.con, fid, "Art. 1.000. A sociedade que instituir filial")
        bad = donna.q_quote(self.con, fid, "As obrigações dos sócios começam")
        self.assertTrue(ok["verified"])
        self.assertFalse(bad["verified"])

    def test_dotted_citation_resolves_to_dotless_id(self):
        for c, frag in (("art. 1.000 do Código Fixture", "#art-1000"),
                        ("Art. 1.000-A do Código Fixture", "#art-1000-A"),
                        ("artigo 1.001 CFX", "#art-1001"),
                        ("art. 1000 do Código Fixture", "#art-1000"),
                        ("art. 999 CFX", "#art-999")):
            self.assertEqual(donna.q_resolve(self.con, c)["id"], EXPR + frag, c)

if __name__ == "__main__":
    unittest.main()
