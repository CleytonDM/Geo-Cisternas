r"""
extrair_logo_colorida.py — Extrai, sem alterar, a versão principal (colorida) da marca
Programa Cisternas do manual de marca (página "Redução máxima") e gera:
  site/img/cisternas_colorida.svg      (fundo transparente, com área de proteção = X)
  site/img/cisternas_colorida_box.svg  (sobre box branco, para fundos instáveis/fotos)
X = altura da letra C de "CISTERNAS" (regra de área de não interferência do manual).
Uso: .venv\Scripts\python pipeline\extrair_logo_colorida.py
"""
from pathlib import Path

import pymupdf

RAIZ = Path(__file__).resolve().parents[1]
MANUAL = RAIZ / "dados" / "referencias" / "CISTERNAS_Manual_de_Marca.pdf"
PAGINA = 5  # índice 0: página 6 do manual
CAIXA = pymupdf.Rect(130, 270, 280, 312)  # região da assinatura nessa página


def hexcor(c):
    return "#%02x%02x%02x" % tuple(round(v * 255) for v in c)


def caminho(itens):
    d, atual = [], None
    for it in itens:
        op = it[0]
        if op == "l":
            a, b = it[1], it[2]
            if atual is None or (a.x, a.y) != atual:
                d.append(f"M{a.x:.3f} {a.y:.3f}")
            d.append(f"L{b.x:.3f} {b.y:.3f}")
            atual = (b.x, b.y)
        elif op == "c":
            a, c1, c2, b = it[1], it[2], it[3], it[4]
            if atual is None or (a.x, a.y) != atual:
                d.append(f"M{a.x:.3f} {a.y:.3f}")
            d.append(f"C{c1.x:.3f} {c1.y:.3f} {c2.x:.3f} {c2.y:.3f} {b.x:.3f} {b.y:.3f}")
            atual = (b.x, b.y)
        elif op == "re":
            r = it[1]
            d.append(f"M{r.x0:.3f} {r.y0:.3f}H{r.x1:.3f}V{r.y1:.3f}H{r.x0:.3f}Z")
            atual = None
        elif op == "qu":
            q = it[1]
            d.append(f"M{q.ul.x:.3f} {q.ul.y:.3f}L{q.ur.x:.3f} {q.ur.y:.3f}L{q.lr.x:.3f} {q.lr.y:.3f}L{q.ll.x:.3f} {q.ll.y:.3f}Z")
            atual = None
    return "".join(d)


def main():
    pg = pymupdf.open(MANUAL)[PAGINA]
    caminhos, bbox, letra_c = [], None, None
    for x in pg.get_drawings():
        if not x.get("fill") or not CAIXA.contains(x["rect"]):
            continue
        regra = "evenodd" if x.get("even_odd") else "nonzero"
        caminhos.append(f'<path fill="{hexcor(x["fill"])}" fill-rule="{regra}" d="{caminho(x["items"])}"/>')
        bbox = x["rect"] if bbox is None else bbox | x["rect"]
        # 1ª letra grande (C de CISTERNAS): a mais à esquerda entre as de altura ~ das letras grandes
        if x["rect"].height > 12 and x["rect"].x0 > 175 and (letra_c is None or x["rect"].x0 < letra_c.x0):
            letra_c = x["rect"]
    X = letra_c.height
    corpo = "\n  ".join(caminhos)
    for nome, box in (("cisternas_colorida.svg", False), ("cisternas_colorida_box.svg", True)):
        m = X
        vb = (bbox.x0 - m, bbox.y0 - m, bbox.width + 2 * m, bbox.height + 2 * m)
        fundo = (f'<rect x="{vb[0]:.3f}" y="{vb[1]:.3f}" width="{vb[2]:.3f}" height="{vb[3]:.3f}" rx="{X*0.25:.3f}" fill="#ffffff"/>\n  '
                 if box else "")
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb[0]:.3f} {vb[1]:.3f} {vb[2]:.3f} {vb[3]:.3f}" '
               f'width="{vb[2]*4:.0f}" height="{vb[3]*4:.0f}">\n'
               f'  <title>Programa Cisternas</title>\n  {fundo}{corpo}\n</svg>\n')
        (RAIZ / "site" / "img" / nome).write_text(svg, encoding="utf-8")
        print(nome, f"X={X:.2f}", [round(v, 1) for v in vb], len(caminhos), "caminhos")


if __name__ == "__main__":
    main()
