"""
03_gerar_tiles.py — Gera os vector tiles (PMTiles) do mapa a partir da base pública.

Usa o GDAL (driver PMTiles, >= 3.8) que vem embutido no pacote Python `pyogrio`,
então não precisa de tippecanoe, WSL nem conda.

- Entrada: [saida].parquet do pipeline/config.toml (gerado por 02_gerar_publico.py).
- Só pontos com coordenada numérica representável em Web Mercator
  (|lat| <= 85,0511 e |lon| <= 180). Os demais existem no parquet/FGB com
  QUALIDADE_COORD, mas não cabem em tiles.
- Atributos: só os listados em [tiles].atributos e [tiles.calculados].
- No zoom máximo todos os pontos são mantidos (verificado no fim; exit 1 se faltar).
  Nos zooms baixos o GDAL pode descartar pontos para respeitar o tamanho do tile.

Uso:
    .venv\\Scripts\\python pipeline\\03_gerar_tiles.py [--config pipeline\\config.toml]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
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


def caminho(p: str | Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else RAIZ / p


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(RAIZ / "pipeline" / "config.toml"))
    args = ap.parse_args()
    cfg = tomllib.loads(caminho(args.config).read_text(encoding="utf-8"))
    col, s, t = cfg["colunas"], cfg["saida"], cfg["tiles"]
    lat = col.get("latitude_saida", col["latitude"])
    lon = col.get("longitude_saida", col["longitude"])
    pq, saida = caminho(s["parquet"]), caminho(s["pmtiles"])
    if not pq.exists():
        sys.exit(f"ERRO: rode antes 02_gerar_publico.py ({pq} não existe)")
    if not set(t["atributos"]).isdisjoint({c.upper() for c in col["pessoais"]}):
        sys.exit("ERRO: [tiles].atributos contém coluna pessoal")

    con = duckdb.connect()
    attrs = ", ".join(f'"{a}"' for a in t["atributos"])
    # Atributos calculados (expressões SQL sobre colunas públicas), ex.: CONTRATO.
    for nome, expr in t.get("calculados", {}).items():
        attrs += f', ({expr}) AS "{nome}"'
    tab = con.sql(
        f"""SELECT {attrs}, "{lat}" AS _lat, "{lon}" AS _lon FROM read_parquet('{pq.as_posix()}')
            WHERE "{lat}" IS NOT NULL AND "{lon}" IS NOT NULL
              AND abs("{lat}") <= {LAT_MERC} AND abs("{lon}") <= 180"""
    ).to_arrow_table()
    total = con.sql(
        f"""SELECT count(*) FROM read_parquet('{pq.as_posix()}')
            WHERE "{lat}" IS NOT NULL AND "{lon}" IS NOT NULL"""
    ).fetchall()[0][0]

    cols = []
    for nome in tab.column_names:
        a = tab[nome]
        if pa.types.is_timestamp(a.type):
            a = pc.strftime(a, format="%Y-%m-%d")
        cols.append(a)
    tab = pa.table(cols, names=tab.column_names)
    x, y = tab["_lon"].to_numpy(), tab["_lat"].to_numpy()
    wkb = np.zeros(len(x), dtype=[("o", "u1"), ("t", "<u4"), ("x", "<f8"), ("y", "<f8")])
    wkb["o"], wkb["t"], wkb["x"], wkb["y"] = 1, 1, x, y
    fixo = pa.Array.from_buffers(pa.binary(21), len(wkb), [None, pa.py_buffer(wkb.tobytes())])
    tab = tab.drop_columns(["_lat", "_lon"]).append_column("geometry", pc.cast(fixo, pa.binary()))

    saida.parent.mkdir(parents=True, exist_ok=True)
    # Gera num arquivo temporário e só substitui o definitivo se a verificação passar
    # (assim o site continua funcionando durante a geração).
    destino = saida
    saida = destino.with_name(destino.stem + ".novo.pmtiles")
    if saida.exists():
        saida.unlink()
    t0 = time.time()
    pyogrio.write_arrow(
        tab, saida, driver="PMTiles", layer=t["camada"],
        geometry_name="geometry", geometry_type="Point", crs="EPSG:4326",
        dataset_options={
            "MINZOOM": t["minzoom"], "MAXZOOM": t["maxzoom"],
            "NAME": "Tecnologias sociais - Programa Cisternas",
            "DESCRIPTION": "Pontos das tecnologias sociais (sem dados pessoais)",
            "MAX_SIZE": t.get("max_size", 500000),
            "MAX_FEATURES": t.get("max_features", 200000),
        },
    )
    seg = time.time() - t0

    # Verificação: todos os pontos presentes no zoom máximo (ids distintos).
    idc = col["id"]
    ids_zmax = _contar_ids(saida, t["camada"], idc, t["maxzoom"])
    res = {
        "pontos_com_coordenada": total,
        "pontos_nos_tiles": tab.num_rows,
        "fora_do_web_mercator_nao_tileados": total - tab.num_rows,
        "ids_distintos_no_zoom_max": ids_zmax,
        "tamanho_bytes": saida.stat().st_size,
        "segundos_gdal": round(seg, 1),
        "gdal": pyogrio.__gdal_version_string__,
    }
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if ids_zmax != tab.num_rows:
        print(f"ERRO: zoom {t['maxzoom']} tem {ids_zmax} pontos, esperado {tab.num_rows}")
        sys.exit(1)
    os.replace(saida, destino)
    print(f"OK: todos os pontos presentes no zoom {t['maxzoom']} -> {destino}")


def _contar_ids(arquivo: Path, camada: str, idc: str, zoom: int) -> int:
    """Lê todos os tiles do zoom indicado e conta IDs distintos (pontos na borda
    aparecem em mais de um tile por causa do buffer)."""
    _, tab = pyogrio.read_arrow(arquivo, layer=camada, columns=[idc], read_geometry=False,
                                ZOOM_LEVEL=zoom)
    return len(pc.unique(tab[idc]))


if __name__ == "__main__":
    main()
