r"""
07_gerar_pontos_zoom_baixo.py: pontos para zoom baixo/médio com desbaste por pixel.

Problema: os tiles de pontos (03) só têm todos os pontos a partir do zoom 9/10; nos zooms
baixos o GDAL descarta pontos para limitar o tamanho do tile, e descarta mais onde é mais
denso (z3 6 %, z5 10 %, z7 34 %, z8 72 %). A densidade visual fica enganosa.

Solução: para cada zoom z de 0 a ZMAX, mantém UM ponto real por célula de ~1 pixel
(tile de 256 px) para cada combinação dos atributos usados pelos filtros em zoom baixo
(UF, modelo, ano da data de referência, "visível pelo seletor" e contrato). Pontos que caem
no mesmo pixel não se distinguem na tela, então o desenho equivale ao de todos os pontos, com
arquivo muito menor. O ponto mantido é um ponto real, na posição original (nenhum ponto
é movido nem criado). Atributos mínimos: ID, UF, MOD, ANO, VIS, CT.

CT = índice do contrato em site/data/resumo.json ("contratos"), o que permite filtrar por
parceria (lista de contratos dela) e por contrato em zoom baixo. Por isso este script roda
DEPOIS do 04, e precisa ser rodado de novo sempre que o 04 for rodado.

Saída: site/tiles/pontos_baixo_z{z}.pmtiles (um arquivo por zoom; camada "pontos").

Uso:
    .venv\Scripts\python pipeline\07_gerar_pontos_zoom_baixo.py
"""
from __future__ import annotations

import json
import math
import time
import tomllib
from pathlib import Path

import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyogrio

RAIZ = Path(__file__).resolve().parents[1]
ZMAX = 8          # a partir de 9 o site usa os tiles completos do 03
LAT_MERC = 85.0511


def main() -> None:
    cfg = tomllib.loads((RAIZ / "pipeline" / "config.toml").read_text(encoding="utf-8"))
    col = cfg["colunas"]
    lat, lon = col.get("latitude_saida", col["latitude"]), col.get("longitude_saida", col["longitude"])
    tol = float(cfg["qualidade"].get("tolerancia_divisa_m", 1000))
    pq = (RAIZ / cfg["saida"]["parquet"]).as_posix()
    con = duckdb.connect()
    # Contratos na mesma ordem do resumo do site (04): chave = nº/ano | executora | parceira.
    resumo_site = json.loads((RAIZ / "site" / "data" / "resumo.json").read_text(encoding="utf-8"))
    con.execute("CREATE TABLE ct (chave VARCHAR, CT USMALLINT)")
    con.executemany("INSERT INTO ct VALUES (?, ?)", [
        (f"{c['contrato']}|{c['executora']}|{c['parceira']}", i) for i, c in enumerate(resumo_site["contratos"])])
    con.execute(f"""
        CREATE TABLE base AS SELECT ID_TEC_SOC_CONSTRUIDA AS ID, SG_UF AS UF, NU_MODELO_TECNOLOGIA AS MOD,
            NU_CONTRATO || '/' || ANO_CONTRATO::VARCHAR || '|' || SG_ENTIDADE_EXECUTORA || '|' || SG_ENTIDADE_PARCEIRA AS chave_ct,
            year(coalesce(DT_FIM_CONSTR, DT_INICIO_CONSTR))::INT AS ANO,
            (coalesce(CO_IBGE_PONTO = CO_IBGE, false) OR coalesce(DIST_LIMITE_MUN_M, 1e12) <= {tol})::INT AS VIS,
            "{lat}" AS lat, "{lon}" AS lon,
            radians("{lon}") AS xm, ln(tan(pi() / 4 + radians("{lat}") / 2)) AS ym
        FROM read_parquet('{pq}')
        WHERE "{lat}" IS NOT NULL AND "{lon}" IS NOT NULL AND abs("{lat}") <= {LAT_MERC} AND abs("{lon}") <= 180""")
    sem = con.execute("SELECT count(*) FROM base WHERE chave_ct NOT IN (SELECT chave FROM ct)").fetchall()[0][0]
    if sem:
        raise SystemExit(f"ERRO: {sem} pontos com contrato fora de site/data/resumo.json; rode o 04 antes do 07.")
    con.execute("CREATE TABLE b2 AS SELECT base.* EXCLUDE (chave_ct), ct.CT FROM base JOIN ct ON ct.chave = base.chave_ct")
    con.execute("DROP TABLE base; ALTER TABLE b2 RENAME TO base")
    total = con.execute("SELECT count(*) FROM base").fetchall()[0][0]
    resumo = {"pontos_total": total, "zooms": {}}
    for z in range(0, ZMAX + 1):
        t0 = time.time()
        cel = 2 * math.pi / (256 * 2 ** z)  # 1 pixel no zoom z, em radianos de Mercator
        tab = con.sql(f"""
            SELECT ID, UF, MOD, ANO, VIS, CT, lat, lon FROM base
            QUALIFY row_number() OVER (PARTITION BY floor(xm / {cel}), floor(ym / {cel}), UF, MOD, ANO, VIS, CT ORDER BY ID) = 1
        """).to_arrow_table()
        x, y = tab["lon"].to_numpy(), tab["lat"].to_numpy()
        wkb = np.zeros(len(x), dtype=[("o", "u1"), ("t", "<u4"), ("x", "<f8"), ("y", "<f8")])
        wkb["o"], wkb["t"], wkb["x"], wkb["y"] = 1, 1, x, y
        fixo = pa.Array.from_buffers(pa.binary(21), len(wkb), [None, pa.py_buffer(wkb.tobytes())])
        tab = tab.drop_columns(["lat", "lon"]).append_column("geometry", pc.cast(fixo, pa.binary()))
        destino = RAIZ / "site" / "tiles" / f"pontos_baixo_z{z}.pmtiles"
        if destino.exists():
            destino.unlink()
        pyogrio.write_arrow(tab, destino, driver="PMTiles", layer="pontos", geometry_name="geometry",
                            geometry_type="Point", crs="EPSG:4326",
                            dataset_options={"MINZOOM": z, "MAXZOOM": z, "MAX_SIZE": 50_000_000,
                                             "MAX_FEATURES": 5_000_000, "NAME": f"pontos_baixo_z{z}",
                                             "DESCRIPTION": "Pontos com desbaste por pixel (1 por pixel por UF/modelo/ano/visibilidade/contrato)"})
        info = {"pontos": tab.num_rows, "MB": round(destino.stat().st_size / 1e6, 2), "s": round(time.time() - t0, 1)}
        resumo["zooms"][z] = info
        print(z, json.dumps(info), flush=True)
    print(json.dumps(resumo, ensure_ascii=False))


if __name__ == "__main__":
    main()
