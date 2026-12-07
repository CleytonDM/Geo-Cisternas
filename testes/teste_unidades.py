"""
teste_unidades.py — Teste do filtro de unidades territoriais especiais (Playwright + Chrome do sistema).

Pré-requisitos: servidor rodando (servir.bat) e dados gerados pelo pipeline/08_gerar_unidades_territoriais.py.
Uso:
    .venv\\Scripts\\python testes\\teste_unidades.py [--url http://localhost:8000/]

Confere, para algumas unidades, o totalizador da tela contra uma contagem independente no parquet
público (DuckDB spatial, ponto dentro da poligonal publicada, só pontos coerentes com o município; tolera
1 % por causa da simplificação da poligonal publicada),
o contorno no mapa, os pontos visíveis dentro da poligonal, os contornos do tipo e a ausência de erros.
Só imprime agregados.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import duckdb
import shapely
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[1]
PQ = (RAIZ / "dados" / "publicos" / "cisternas_publico.parquet").as_posix()
DADOS = RAIZ / "site" / "data"
resultados: list[bool] = []


def ok(nome: str, cond: bool, det: str = "") -> None:
    resultados.append(bool(cond))
    print(("OK   " if cond else "FALHA") + f"  {nome}  {det}")


def esperado(con, u: dict) -> int:
    g = json.loads((DADOS / "unidades" / f"{u['id']}.geojson").read_text(encoding="utf-8"))["features"][0]["geometry"]
    wkt = shapely.geometry.shape(g).wkt
    x0, y0, x1, y1 = u["bbox"]
    return con.execute(f"""
        SELECT count(*) FROM read_parquet('{PQ}')
        WHERE GE_LATITUDE BETWEEN {y0 - 0.01} AND {y1 + 0.01} AND GE_LONGITUDE BETWEEN {x0 - 0.01} AND {x1 + 0.01}
          AND (CO_IBGE_PONTO = CO_IBGE OR coalesce(DIST_LIMITE_MUN_M, 1e12) <= 1000)
          AND ST_Contains(ST_GeomFromText('{wkt}'), ST_Point(GE_LONGITUDE, GE_LATITUDE))""").fetchone()[0]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000/")
    args = ap.parse_args()
    U = json.loads((DADOS / "unidades.json").read_text(encoding="utf-8"))
    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    com = [u for u in U["unidades"] if u["poligonal"] and u["n"] > 0]
    amostra = sorted(com, key=lambda u: -u["n"])[:3] + [next(u for u in com if u["tipo"] == t) for t in (1, 2, 3, 4)]
    erros: list[str] = []
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        pg.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
        pg.goto(args.url)
        pg.wait_for_function("window.__app && window.__app.unidades && window.__app.unidades()", timeout=90000)
        pg.evaluate("document.getElementById('sec-unidades').open = true")
        # Tipo escolhido logo na carga: contornos aparecem e totalizador = total do tipo.
        pg.select_option("#f-ut-tipo", "5")
        pg.wait_for_function("window.__mapa.queryRenderedFeatures({layers:['ut-tipo-linha']}).length > 0", timeout=30000)
        tela = int(pg.inner_text("#total-num").replace(".", ""))
        t5 = next(t for t in U["tipos"] if t["cod"] == 5)
        ok("tipo Terra Indígena: contornos e totalizador", tela == t5["n"], f"tela={tela} esperado={t5['n']}")
        pg.select_option("#f-ut-tipo", "")
        for u in amostra:
            j = U["unidades"].index(u)
            pg.evaluate(f"window.__app.selecionarUnidade({j})")
            pg.wait_for_timeout(1500)
            pg.wait_for_function("window.__mapa.loaded()", timeout=60000)
            tela = int(pg.inner_text("#total-num").replace(".", ""))
            esp = esperado(con, u)
            dentro = pg.evaluate("""() => {
                const m = window.__mapa;
                const fs = m.queryRenderedFeatures({layers: ['pontos', 'pontos-amostra']});
                return fs.length; }""")
            contorno = pg.evaluate("window.__mapa.queryRenderedFeatures({layers:['ut-sel-linha']}).length")
            # A contagem do pipeline usa a poligonal original; a publicada é simplificada (~30 m), então
            # pontos colados no limite podem divergir: tolera 1 % (mínimo 2 pontos).
            ok(f"unidade {u['nome']}", tela == u["n"] and abs(esp - tela) <= max(2, tela // 100)
               and contorno > 0 and dentro > 0,
               f"tela={tela} parquet={esp} lista={u['n']} pontos renderizados={dentro} contorno={contorno}")
        pg.evaluate("window.__app.limparUnidade()")
        pg.wait_for_timeout(1000)
        tela = int(pg.inner_text("#total-num").replace(".", ""))
        ok("limpar unidade volta ao total", tela == json.loads((DADOS / "resumo.json").read_text(encoding="utf-8"))["total"], f"tela={tela}")
        b.close()
    ok("sem erros no console", not erros, f"{len(erros)} erros")
    print(f"\n{sum(resultados)}/{len(resultados)} verificações OK")
    sys.exit(0 if all(resultados) else 1)


if __name__ == "__main__":
    main()
