"""Testes com conteúdo fictício. Execute python3 scripts/testar.py."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from gerar import gerar, validar


def exemplo():
    grupos = []
    for i, nome in enumerate(["Comuns", "Específicos"]):
        disciplinas = []
        for j in range(5):
            codigos = ["1", "1.1", "1.1.1"] + [str(x) for x in range(2, 19+2*(i+j))]
            itens = [dict(codigo=c, texto="Exemplo didático.", estudado=k==0)
                     for k, c in enumerate(codigos)]
            disciplinas.append(dict(nome="Matéria fictícia", aba=f"Área {i}-{j}",
                                    referencia="p. 1", itens=itens))
        grupos.append(dict(nome=nome, disciplinas=disciplinas))
    return dict(titulo="Prova fictícia", fontes=["Documento simulado"], grupos=grupos)


class Teste(unittest.TestCase):
    def test_pasta(self):
        doc = exemplo()
        original = deepcopy(doc)
        with TemporaryDirectory() as tmp:
            for sim in (False, True):
                dest = Path(tmp) / f"{sim}.xlsx"
                gerar(doc, dest, sim)
                self.assertEqual(original, doc)
                with self.assertRaises(FileExistsError):
                    gerar(doc, dest)
                with ZipFile(dest) as z:
                    self.assertIsNone(z.testzip())
                    def xml(path):
                        return ET.fromstring(z.read("xl/"+path))
                    self.assertIn("xl/featurePropertyBag/featurePropertyBag.xml", z.namelist())
                    abas = xml("workbook.xml").findall(".//{*}sheet")
                    self.assertEqual(len(abas), 12)
                    self.assertEqual(abas[0].get("name"), "Painel")
                    self.assertEqual(abas[-1].get("name"), "Fonte")
                    p = xml("worksheets/sheet1.xml")
                    links = p.findall(".//{*}hyperlink")
                    self.assertEqual(len(links), 10)
                    self.assertEqual(len(p.findall(".//{*}cfRule")), 65)
                    n = k = 0
                    for i, link in enumerate(links):
                        self.assertEqual(link.get("location"), "'"+abas[i+1].get("name")+"'!A1")
                        s = xml(f"worksheets/sheet{i+2}.xml")
                        self.assertEqual(s.find(".//{*}hyperlink").get("location"), "'Painel'!A1")
                        checks = s.findall(".//{*}c[@t='b']")
                        self.assertEqual(len(checks), len(doc["grupos"][i//5]["disciplinas"][i%5]["itens"]))
                        n += len(checks)
                        k += sum(int(c.find("{*}v").text) for c in checks)
                        self.assertEqual(s.find(".//{*}cfRule/{*}formula").text, "$B4=TRUE")
                    def valor(cell):
                        return float(p.find(f".//{{*}}c[@r='{cell}']/{{*}}v").text)
                    self.assertEqual(valor("B3"), n)
                    self.assertEqual(valor("C3"), k)
                    self.assertAlmostEqual(valor("E3"), k/n)
                    if sim:
                        self.assertEqual(valor("E5"), .4)
                        self.assertEqual(valor("E6"), 1)
                    else:
                        self.assertEqual(k, 10)
                    estilos = xml("styles.xml").findall(".//{*}alignment")
                    self.assertIn("6", [f.get("indent") for f in estilos])

    def test_invalidos(self):
        for codigo in ["1", "2.1", "1.1.2.3"]:
            doc = exemplo()
            doc["grupos"][0]["disciplinas"][0]["itens"][1]["codigo"] = codigo
            with self.assertRaises(ValueError):
                validar(doc)


if __name__ == "__main__":
    unittest.main()
