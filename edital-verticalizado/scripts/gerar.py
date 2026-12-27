"""Gera um XLSX novo a partir de uma transcrição já conferida."""
import argparse
import json
import re
import textwrap
from pathlib import Path
import xlsxwriter

CORES = [(0, 25, "#E45B56"), (25, 50, "#F28C36"), (50, 75, "#E9BB35"),
         (75, 90, "#86BE54"), (90, 101, "#159767")]


def validar(doc):
    abas = {"painel", "fonte", "history"}
    if not doc["titulo"].strip() or not doc["fontes"] or not doc["grupos"]:
        raise ValueError("Informe título, fontes e grupos")
    for g in doc["grupos"]:
        if not g["disciplinas"] or not g["nome"].strip():
            raise ValueError("Grupo vazio")
        for d in g["disciplinas"]:
            aba = d["aba"]
            if (not aba.strip() or aba.casefold() in abas or len(aba) > 31
                    or re.search(r"[\[\]:*?/\\]|^'|'$", aba)):
                raise ValueError(f"Aba inválida ou repetida: {aba}")
            abas.add(aba.casefold())
            if not d["itens"] or not d["nome"].strip() or not d["referencia"].strip():
                raise ValueError(f"Disciplina incompleta: {aba}")
            ids, pilha = set(), []
            for item in d["itens"]:
                cod = item["codigo"].removesuffix(".")
                decimal = re.fullmatch(r"\d+(\.\d+)*", cod)
                if not decimal and not ("nivel" in item and "id" in item):
                    raise ValueError(f"Informe id e nivel em {aba}: {cod}")
                nivel = item.get("nivel", cod.count("."))
                chave = item.get("id", cod)
                if (not chave or chave in ids or not item["texto"].strip()
                        or type(nivel) is not int or not 0 <= nivel <= len(pilha)
                        or type(item.get("estudado", False)) is not bool):
                    raise ValueError(f"Item inválido, repetido ou órfão em {aba}: {cod}")
                if decimal and nivel and "nivel" not in item and pilha[nivel-1] != cod.rsplit(".", 1)[0]:
                    raise ValueError(f"Pai incorreto em {aba}: {cod}")
                pilha[nivel:] = [cod]
                ids.add(chave)


def gerar(doc, destino, simular=False):
    validar(doc)
    if not hasattr(xlsxwriter.worksheet.Worksheet, "insert_checkbox"):
        raise RuntimeError("Atualize o XlsxWriter para suporte a caixas nativas")
    with Path(destino).open("xb") as arquivo, xlsxwriter.Workbook(
        arquivo, {"strings_to_formulas": False, "strings_to_urls": False}
    ) as wb:
        def estilo(bg="#FFFFFF", cor="#18354A", tam=14, **op):
            return wb.add_format(dict(bg_color=bg, font_color=cor, font_size=tam,
                                      valign="vcenter", text_wrap=True, **op))

        titulo = estilo("#163248", "white", 18, bold=True)
        cab = estilo("#254B63", "white", 13, bold=True)
        voltar = estilo("#096B62", "white", 11, align="center", underline=True)
        link = estilo(cor="#075F86", tam=13, underline=True)
        bloco = estilo("#DCEDEB", "#12544F", bold=True)
        normal = estilo(tam=12)
        caixa = estilo(cor="#096B62", align="center", checkbox=True)
        verde = wb.add_format({"bg_color": "#D9F2D9"})
        recuos = {}
        painel = wb.add_worksheet("Painel")
        painel.hide_gridlines(2)
        painel.set_column("A:A", 39)
        painel.set_column("B:D", 12, None, {"hidden": True})
        painel.set_column("E:E", 13)
        painel.set_column_pixels("F:DA", 5)
        painel.set_default_row(29)
        nome = ("SIMULAÇÃO | " if simular else "") + doc["titulo"]
        painel.merge_range("A1:DA1", nome, titulo)
        painel.set_row(0, 38 * (1 + len(nome)//65))
        painel.write_row("A2", ["Disciplina", "Total", "Estudados", "Pendentes"], cab)
        painel.merge_range("E2:DA2", "Conclusão", cab)
        barras = [(lo, hi, wb.add_format({"bg_color": cor})) for lo, hi, cor in CORES]
        fundos = [estilo(bg, cor, 13, bold=True, align="center", num_format="0.0%")
                  for bg, cor in [("#E4EDF4", "#18354A"), ("#C6E1E0", "#12544F"),
                                  ("#163248", "#FFFFFF")]]

        def linha(i, rotulo, total, feitos, n, k, tipo):
            if tipo:
                painel.write(f"A{i}", rotulo, bloco if tipo == 1 else cab)
            painel.write_formula(f"B{i}", total, None, n)
            painel.write_formula(f"C{i}", feitos, None, k)
            painel.write_formula(f"D{i}", f"=B{i}-C{i}", None, n-k)
            painel.write_formula(f"E{i}", f"=IF(B{i}=0,0,C{i}/B{i})", fundos[tipo], k/n)
            for col in range(5, 105):
                painel.write_blank(i-1, col, None, fundos[tipo])
            for lo, hi, fmt in barras:
                formula = (f"=AND($E{i}>={lo}/100,$E{i}<{hi}/100,"
                           f"COLUMN()-5<=ROUND($E{i}*100,0))")
                painel.conditional_format(f"F{i}:DA{i}", {
                    "type": "formula", "criteria": formula, "format": fmt})

        i, indice, grupos, refs = 4, 0, [], []
        for grupo in doc["grupos"]:
            inicio = i
            i += 1
            total = feitos = 0
            for d in grupo["disciplinas"]:
                aba = d["aba"]
                ref = "'" + aba.replace("'", "''") + "'!"
                itens = d["itens"]
                n = len(itens)
                k = sum(t.get("estudado", False) for t in itens)
                if simular:
                    k = round(n * (40, 100, 65, 20, 82, 53, 12, 75, 92, 35)[indice % 10]/100)
                indice += 1
                total += n
                feitos += k
                refs.append((aba, d["referencia"]))
                s = wb.add_worksheet(aba)
                s.hide_gridlines(2)
                s.set_column("A:A", 112)
                s.set_column("B:B", 21)
                s.set_default_row(32)
                s.write("A1", d["nome"], titulo)
                s.set_row(0, 32 * (1 + len(d["nome"])//55))
                s.write_url("B1", "internal:'Painel'!A1", voltar, "Voltar ao Painel")
                label = grupo["nome"].replace('"', '""')
                s.write_formula("A2", f'="{label} | "&COUNTA(A4:A1048576)&" itens"',
                                normal, f'{grupo["nome"]} | {n} itens')
                s.write_formula("B2", "=COUNTIF(B4:B1048576,TRUE)", bloco, k)
                s.write_row("A3", ["Conteúdo", "Estudado"], cab)
                for j, t in enumerate(itens):
                    nivel = t.get("nivel", t["codigo"].removesuffix(".").count("."))
                    if nivel not in recuos:
                        recuos[nivel] = estilo(indent=min(15, nivel*3), bold=nivel == 0)
                    texto = (t["codigo"] + " " + t["texto"]).strip()
                    if len(texto) > 32767:
                        raise ValueError("Item maior que o limite de uma célula")
                    s.write_string(j+3, 0, texto, recuos[nivel])
                    linhas = len(textwrap.wrap(texto, max(30, 74-6*nivel)))
                    s.set_row(j+3, min(409, 10+22*linhas))
                    s.insert_checkbox(j+3, 1, j < k if simular else t.get("estudado", False), caixa)
                s.conditional_format(f"A4:B{n+3}", {
                    "type": "formula", "criteria": "=$B4=TRUE", "format": verde})
                painel.write_url(f"A{i}", "internal:" + ref + "A1", link, aba)
                linha(i, aba, f"=COUNTA({ref}A4:A1048576)", f"={ref}B2", n, k, 0)
                i += 1
            linha(inicio, grupo["nome"], f"=SUM(B{inicio+1}:B{i-1})",
                  f"=SUM(C{inicio+1}:C{i-1})", total, feitos, 1)
            grupos.append((inicio, total, feitos))

        def soma(col):
            return "=" + "+".join(f"{col}{row}" for row, _, _ in grupos)

        n, k = sum(g[1] for g in grupos), sum(g[2] for g in grupos)
        linha(3, "Progresso geral", soma("B"), soma("C"), n, k, 2)
        painel.merge_range(f"A{i}:DA{i}", "Cada item ou subitem marcado conta uma vez.", normal)
        fonte = wb.add_worksheet("Fonte")
        fonte.set_column("A:A", 39)
        fonte.set_column("B:B", 95)
        fonte.set_default_row(38)
        fonte.write_row("A1", ["Documento", nome], cab)
        for j, texto in enumerate(doc["fontes"], 1):
            fonte.write_row(j, 0, ["Fonte oficial ou fornecida", texto], normal)
            fonte.set_row(j, min(409, 30*(1+len(texto)//75)))
        j = len(doc["fontes"])+1
        for aba, local in refs:
            fonte.write_row(j, 0, [aba, local], normal)
            j += 1
        for (row, count, done), label in zip(grupos + [(3, n, k)], [g["nome"] for g in doc["grupos"]] + ["Progresso geral"]):
            for col, valor, legenda in [("B", count, "Itens"), ("C", done, "Estudados"),
                                        ("E", done/count, "Conclusão")]:
                fonte.write_string(j, 0, f"{label} · {legenda}", normal)
                fonte.write_formula(j, 1, f"=Painel!{col}{row}", fundos[0] if col=="E" else normal, valor)
                j += 1


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("entrada", type=Path)
    cli.add_argument("saida", type=Path)
    cli.add_argument("--simular", action="store_true")
    args = cli.parse_args()
    gerar(json.loads(args.entrada.read_text(encoding="utf-8")), args.saida, args.simular)
