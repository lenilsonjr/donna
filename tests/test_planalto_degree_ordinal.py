"""Planalto adapter: some pages type the ordinal mark of an article number
as a degree sign ("Art. 1°", Lei 8.078/1990) next to the usual "º" and "o".
No network: fetch is patched with an HTML fixture shaped like the real pages
(windows-1252, no charset)."""
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_donna import DonnaCase  # noqa: E402
import donna  # noqa: E402

WORK = ("br", "2099", "lei", "3")
EXPR = "br/2099/lei/3@consolidated:pt-BR"
CFG = {"source": donna.planalto_acquire, "url": "fixture://planalto",
       "title": "Código Fixture do Consumidor - Lei n.º 3/2099", "aliases": "CFC"}
PAGE = """<html><body>
<p>LEI Nº 3, DE 1º DE JANEIRO DE 2099.</p>
<p>Art. 1° O presente código estabelece normas de proteção do consumidor.</p>
<p>Art. 2° Consumidor é toda pessoa que adquire produto como destinatário final.</p>
<p>Parágrafo único. Equipara-se a consumidor a coletividade de pessoas.</p>
<p>Art. 3º Fornecedor é toda pessoa que desenvolve atividade de produção.</p>
<p>Art. 4<sup>o</sup> A Política Nacional tem por objetivo o atendimento das necessidades.</p>
<p>Art. 5° Para a execução da Política Nacional, o poder público contará com instrumentos.</p>
<p>Brasília, 1º de janeiro de 2099.</p>
</body></html>""".encode("windows-1252")

class TestPlanaltoDegreeOrdinal(DonnaCase):
    def setUp(self):
        super().setUp()
        for p in (mock.patch.object(donna, "fetch", return_value=PAGE),
                  mock.patch.dict(donna.WORKS, {WORK: CFG})):
            p.start()
            self.addCleanup(p.stop)
        donna.ingest(self.con, "br/2099/lei/3")

    def test_degree_sign_headings_are_articles(self):
        numbers = [r[0] for r in self.con.execute(
            "SELECT number FROM fragments WHERE expression_id = ? ORDER BY ord",
            (EXPR,))]
        self.assertEqual(numbers, ["1", "2", "3", "4", "5"])
        checks = json.loads(self.con.execute(
            "SELECT checks_json FROM attestations WHERE expression_id = ?",
            (EXPR,)).fetchone()[0])
        self.assertEqual(checks["numbering_gaps"], [])

    def test_text_keeps_the_sign_as_printed(self):
        fid = EXPR + "#art-2"
        text = donna.q_text(self.con, fid)["text"]
        self.assertTrue(text.startswith("Art. 2° Consumidor"))
        self.assertIn("Parágrafo único.", text)
        self.assertNotIn("Art. 3º", text)
        ok = donna.q_quote(self.con, fid, "Art. 2° Consumidor é toda pessoa que adquire produto")
        bad = donna.q_quote(self.con, fid, "Fornecedor é toda pessoa")
        self.assertTrue(ok["verified"])
        self.assertFalse(bad["verified"])

if __name__ == "__main__":
    unittest.main()
