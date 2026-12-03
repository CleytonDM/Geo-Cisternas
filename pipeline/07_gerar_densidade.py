r"""
07_gerar_densidade.py: camadas de DENSIDADE pré-agregada para zoom baixo/médio.

Os tiles de pontos (03) só têm todos os pontos a partir do zoom 10 (o GDAL descarta pontos
nos zooms baixos para limitar o tamanho do tile: z5 ≈ 10 %, z7 ≈ 34 %, z8 ≈ 72 %). Isso
deixava a densidade enganosa em visão regional. Este script agrega TODOS os pontos do
parquet público numa grade regular em Web Mercator e grava uma camada por faixa de zoom:

    site/tiles/densidade_z5.pmtiles   células de ~19,6 km, zooms 0–5
    site/tiles/densidade_z7.pmtiles   células de ~4,9 km,  zooms 6–7
    site/tiles/densidade_z8.pmtiles   células de ~2,4 km,  zooms 8–9

Cada feição é o centro de uma célula com a contagem N de tecnologias, quebrada por
UF, modelo (MOD), ano da data de referência (ANO) e VIS (1 = dentro do município informado
ou a até a tolerância da divisa; 0 = oculto pelo seletor do site). Assim o site filtra a
densidade por UF, modelo, ano e pelo seletor. Nenhuma coordenada individual é publicada aqui:
só centros de células e contagens. Nenhum ponto é movido nos dados.

Uso:
    .venv\Scripts\python pipeline\07_gerar_densidade.py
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
LAT_MERC = 85.0511
PX = 4  # lado da célula em pixels no zoom de referência (tiles de 256 px)
FAIXAS = [  # (nome, zoom de referência da célula, minzoom, maxzoom)
    ("densidade_z5", 5, 0, 5),
    ("densidade_z7", 7, 6, 7),
    ("densidade_z8", 8, 8, 9),
]


def main() -> None:
    cfg = tomllib.loads((RAIZ / "pipeline" / "config.toml").read_text(encoding="utf-8"))
    col = cfg["colunas"]
    lat, lon = col.get("latitude_saida", col["latitude"]), col.get("longitude_saida", col["longitude"])
    tol = float(cfg["qualidade"].get("tolerancia_divisa_m", 1000))
    pq = (RAIZ / cfg["saida"]["parquet"]).as_posix()
    con = duckdb.connect()
    con.execute(f"""
        CREATE TABLE p AS SELECT SG_UF AS uf, NU_MODELO_TECNOLOGIA AS mod,
            year(coalesce(DT_FIM_CONSTR, DT_INICIO_CONSTR)) AS ano,
            (coalesce(CO_IBGE_PONTO = CO_IBGE, false) OR coalesce(DIST_LIMITE_MUN_M, 1e12) <= {tol})::INT AS vis,
            radians("{lon}") AS xm, ln(tan(pi() / 4 + radians("{lat}") / 2)) AS ym
        FROM read_parquet('{pq}')
        WHERE "{lat}" IS NOT NULL AND "{lon}" IS NOT NULL AND abs("{lat}") <= {LAT_MERC} AND abs("{lon}") <= 180""")
    total = con.execute("SELECT count(*) FROM p").fetchall()[0][0]
    resumo = {"pontos_agregados": total, "faixas": []}
    for nome, zref, zmin, zmax in FAIXAS:
        t0 = time.time()
        cel = 2 * math.pi / (256 * 2 ** zref) * PX  # em radianos de Mercator
        tab = con.sql(f"""
            SELECT uf AS UF, mod AS MOD, ano AS ANO, vis AS VIS, count(*)::INT AS N,
                   (floor(xm / {cel}) + 0.5) * {cel} AS cx, (floor(ym / {cel}) + 0.5) * {cel} AS cy
            FROM p GROUP BY ALL""").to_arrow_table()
        lonc = np.degrees(tab["cx"].to_numpy())
        latc = np.degrees(2 * np.arctan(np.exp(tab["cy"].to_numpy())) - math.pi / 2)
        wkb = np.zeros(len(lonc), dtype=[("o", "u1"), ("t", "<u4"), ("x", "<f8"), ("y", "<f8")])
        wkb["o"], wkb["t"], wkb["x"], wkb["y"] = 1, 1, lonc, latc
        fixo = pa.Array.from_buffers(pa.binary(21), len(wkb), [None, pa.py_buffer(wkb.tobytes())])
        tab = tab.drop_columns(["cx", "cy"]).append_column("geometry", pc.cast(fixo, pa.binary()))
        destino = RAIZ / "site" / "tiles" / f"{nome}.pmtiles"
        if destino.exists():
            destino.unlink()
        pyogrio.write_arrow(tab, destino, driver="PMTiles", layer="densidade",
                            geometry_name="geometry", geometry_type="Point", crs="EPSG:4326",
                            dataset_options={"MINZOOM": zmin, "MAXZOOM": zmax, "MAX_SIZE": 8_000_000,
                                             "MAX_FEATURES": 2_000_000, "NAME": nome,
                                             "DESCRIPTION": "Densidade de tecnologias (contagem por célula)"})
        # Conferência: a soma de N em cada zoom deve ser o total de pontos (nada descartado)
        somas = {}
        for z in range(zmin, zmax + 1):
            _, lido = pyogrio.read_arrow(destino, layer="densidade", columns=["N"], read_geometry=False, ZOOM_LEVEL=z)
            somas[z] = int(pc.sum(lido["N"]).as_py() or 0)
        info = {"arquivo": destino.name, "celula_km": round(cel * 6378.137, 1), "zooms": [zmin, zmax],
                "feicoes": tab.num_rows, "bytes": destino.stat().st_size, "soma_N_por_zoom": somas,
                "segundos": round(time.time() - t0, 1)}
        resumo["faixas"].append(info)
        print(json.dumps(info, ensure_ascii=False))
    ok = all(all(v >= total for v in f["soma_N_por_zoom"].values()) for f in resumo["faixas"])
    print(f"total de pontos: {total} — {'OK: todos os pontos presentes em todos os zooms' if ok else 'ATENÇÃO: há zoom com pontos faltando'}")


if __name__ == "__main__":
    main()
