"""
02_gerar_publico.py — Gera a base PÚBLICA do mapa a partir da base bruta.

- Remove os campos pessoais (LGPD) e campos inúteis listados em pipeline/config.toml.
- Converte latitude/longitude para DOUBLE sem alterar o valor (aceita texto "'-9,123"
  com apóstrofo e vírgula decimal, ou colunas já numéricas).
- NÃO corrige coordenadas: apenas classifica a qualidade (QUALIDADE_COORD + FLAG_*).
- Grava:
    dados/publicos/cisternas_publico.parquet  (todas as linhas)
    dados/publicos/cisternas_pontos.fgb       (só linhas com coordenada numérica)
- Verificação final de privacidade: termina com exit 1 se aparecer coluna pessoal
  ou valor com formato de CPF válido (11 dígitos com DV correto) em qualquer saída.

Uso:
    .venv\\Scripts\\python pipeline\\02_gerar_publico.py [--config pipeline\\config.toml] [--entrada ARQ]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import tomllib
from pathlib import Path

import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyogrio
import shapely
from pyproj import Geod

RAIZ = Path(__file__).resolve().parents[1]


def caminho(p: str | Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else RAIZ / p


def sql_str(s: str) -> str:
    return "'" + str(s).replace("'", "''") + "'"


def ident(c: str) -> str:
    return '"' + c.replace('"', '""') + '"'


# --------------------------------------------------------------------------- CPF
def cpf_valido(s) -> bool:
    if s is None:
        return False
    s = re.sub(r"[.\-\s]", "", str(s))
    if len(s) != 11 or not s.isdigit() or s == s[0] * 11:
        return False
    d = [int(x) for x in s]
    for i in (9, 10):
        if (sum(d[j] * (i + 1 - j) for j in range(i)) * 10) % 11 % 10 != d[i]:
            return False
    return True


def carregar_config(args) -> dict:
    cfg = tomllib.loads(caminho(args.config).read_text(encoding="utf-8"))
    if args.entrada:
        cfg["entrada"]["arquivo"] = args.entrada
    return cfg


def ler_entrada(con, cfg) -> None:
    arq = caminho(cfg["entrada"]["arquivo"])
    if not arq.exists():
        sys.exit(f"ERRO: entrada não encontrada: {arq}")
    if arq.suffix.lower() == ".parquet":
        con.execute(f"CREATE TABLE bruto AS SELECT * FROM read_parquet({sql_str(arq.as_posix())})")
    else:
        e = cfg["entrada"]
        con.execute(
            f"CREATE TABLE bruto AS SELECT * FROM read_csv({sql_str(arq.as_posix())}, "
            f"delim={sql_str(e.get('delimitador', ','))}, quote={sql_str(e.get('aspas', '\"'))}, "
            f"escape={sql_str(e.get('aspas', '\"'))}, header=true, all_varchar=true, strict_mode=true)"
        )


def montar_publico(con, cfg) -> list[str]:
    col = cfg["colunas"]
    q = cfg["qualidade"]
    tipos = cfg.get("tipos", {})
    existentes = [r[0] for r in con.execute("DESCRIBE bruto").fetchall()]
    tipo_de = {r[0]: r[1] for r in con.execute("DESCRIBE bruto").fetchall()}
    lat, lon = col["latitude"], col["longitude"]
    for c in (lat, lon):
        if c not in existentes:
            sys.exit(f"ERRO: coluna de coordenada '{c}' não existe na entrada.")
    fora = set(col.get("pessoais", [])) | set(col.get("remover", [])) | {lat, lon}

    def coord(c: str) -> tuple[str, str]:
        """(expressão DOUBLE, expressão de texto para contar casas decimais)."""
        if tipo_de[c] in ("DOUBLE", "FLOAT", "DECIMAL") or tipo_de[c].startswith("DECIMAL"):
            return f"{ident(c)}::DOUBLE", f"{ident(c)}::VARCHAR"
        txt = f"replace(ltrim(trim({ident(c)}::VARCHAR), ''''), ',', '.')"
        return f"TRY_CAST({txt} AS DOUBLE)", txt

    elat, tlat = coord(lat)
    elon, tlon = coord(lon)

    sel = []
    for c in existentes:
        if c in fora:
            continue
        if c in tipos.get("timestamp", []):
            sel.append(f"TRY_CAST({ident(c)} AS TIMESTAMP) AS {ident(c)}")
        elif c in tipos.get("inteiro", []):
            sel.append(f"TRY_CAST({ident(c)} AS BIGINT) AS {ident(c)}")
        else:
            sel.append(ident(c))
    # Garante que as colunas de saída de coordenada não colidam com outras.
    lat_out, lon_out = col.get("latitude_saida", lat), col.get("longitude_saida", lon)

    ibge = ident(col["municipio_ibge"])
    dentro = f"(lat BETWEEN {q['lat_min']} AND {q['lat_max']} AND lon BETWEEN {q['lon_min']} AND {q['lon_max']})"
    invertida = f"(lon BETWEEN {q['lat_min']} AND {q['lat_max']} AND lat BETWEEN {q['lon_min']} AND {q['lon_max']})"
    con.execute(f"""
        CREATE TABLE base AS
        SELECT {', '.join(sel)},
               {elat} AS lat, {elon} AS lon,
               length(regexp_extract({tlat}, '\\.([0-9]+)', 1)) AS casas_lat,
               length(regexp_extract({tlon}, '\\.([0-9]+)', 1)) AS casas_lon,
               row_number() OVER () AS _ordem
        FROM bruto""")
    con.execute("DROP TABLE bruto")

    # Município onde o ponto efetivamente cai (malha oficial do IBGE) — o ponto não é alterado.
    mun = municipio_do_ponto(con, cfg, col["municipio_ibge"], dentro)
    con.register("_mun", mun)
    con.execute(f"""
        CREATE TABLE q AS
        WITH b AS (SELECT *, lat IS NOT NULL AND lon IS NOT NULL AS tem FROM base),
        dup AS (SELECT lat AS dlat, lon AS dlon, count(*) AS n FROM b WHERE tem GROUP BY 1, 2)
        SELECT b.*, m.CO_IBGE_PONTO, m.NO_MUNICIPIO_PONTO, m.DIST_LIMITE_MUN_M,
          coalesce(d.n, 0) AS _n_mesmo_ponto
        FROM b
        LEFT JOIN _mun m ON m._ordem = b._ordem
        LEFT JOIN dup d ON d.dlat = b.lat AND d.dlon = b.lon""")
    con.unregister("_mun")
    con.execute("DROP TABLE base")

    flags = {
        "FLAG_SEM_COORDENADA": "NOT tem",
        "FLAG_FORA_BRASIL": f"tem AND NOT {dentro}",
        "FLAG_INVERTIDA": f"tem AND NOT {dentro} AND {invertida}",
        "FLAG_LAT_EH_LON": f"tem AND NOT {dentro} AND NOT {invertida} AND lat < {q['lat_min']} AND lat >= {q['lon_min']} AND lon BETWEEN {q['lon_min']} AND {q['lon_max']}",
        "FLAG_DUAS_LATITUDES": f"tem AND NOT {dentro} AND NOT {invertida} AND lat BETWEEN {q['lat_min']} AND {q['lat_max']} AND lon BETWEEN {q['lat_min']} AND {q['lat_max']}",
        "FLAG_MAGNITUDE_IMPOSSIVEL": f"tem AND (abs(lat) > {abs(q['lon_min'])} OR abs(lon) > 180)",
        "FLAG_LAT_IGUAL_LON": "tem AND lat = lon",
        "FLAG_POUCAS_CASAS_DECIMAIS": f"tem AND (coalesce(casas_lat, 0) < {q['min_casas_decimais']} OR coalesce(casas_lon, 0) < {q['min_casas_decimais']})",
        "FLAG_PONTO_DUPLICADO": "tem AND _n_mesmo_ponto > 1",
        "FLAG_FORA_MUNICIPIO": f"coalesce(DIST_LIMITE_MUN_M > {q['tolerancia_divisa_m']}, false)",
        "FLAG_DIVISA_MUNICIPAL": f"coalesce(DIST_LIMITE_MUN_M <= {q['tolerancia_divisa_m']}, false)",
    }
    # Categoria principal: o problema mais grave (ordem abaixo).
    ordem = [
        ("sem_coordenada", "FLAG_SEM_COORDENADA"),
        ("lat_igual_lon", "FLAG_LAT_IGUAL_LON"),
        ("invertida", "FLAG_INVERTIDA"),
        ("magnitude_impossivel", "FLAG_MAGNITUDE_IMPOSSIVEL"),
        ("fora_brasil_lat_eh_lon", "FLAG_LAT_EH_LON"),
        ("fora_brasil_duas_latitudes", "FLAG_DUAS_LATITUDES"),
        ("fora_brasil_outros", "FLAG_FORA_BRASIL"),
        ("fora_do_municipio", "FLAG_FORA_MUNICIPIO"),
        ("poucas_casas_decimais", "FLAG_POUCAS_CASAS_DECIMAIS"),
        ("ponto_duplicado", "FLAG_PONTO_DUPLICADO"),
        ("na_divisa_municipal", "FLAG_DIVISA_MUNICIPAL"),  # aviso leve: conta como utilizável
    ]
    flag_sql = ",\n".join(f"({e}) AS {k}" for k, e in flags.items())
    cat_sql = "CASE " + " ".join(f"WHEN {f} THEN '{c}'" for c, f in ordem) + " ELSE 'ok' END"
    pub_cols = [c for c in [r[0] for r in con.execute("DESCRIBE q").fetchall()]
                if c not in ("lat", "lon", "casas_lat", "casas_lon", "_ordem", "_n_mesmo_ponto", "tem",
                              "CO_IBGE_PONTO", "NO_MUNICIPIO_PONTO", "DIST_LIMITE_MUN_M")]
    con.execute(f"""
        CREATE TABLE publico AS
        WITH f AS (SELECT *, {flag_sql} FROM q)
        SELECT {', '.join(ident(c) for c in pub_cols)},
               lat AS {ident(lat_out)}, lon AS {ident(lon_out)},
               {cat_sql} AS QUALIDADE_COORD,
               ({' + '.join(f'{k}::INT' for k in flags)}) AS N_PROBLEMAS_COORD,
               {', '.join(flags)},
               CO_IBGE_PONTO, NO_MUNICIPIO_PONTO, DIST_LIMITE_MUN_M
        FROM f ORDER BY _ordem""")
    con.execute("DROP TABLE q")
    return [c for c, _ in ordem] + ["ok"]


def municipio_do_ponto(con, cfg, col_ibge: str, dentro: str) -> pa.Table:
    """Para cada ponto dentro do retângulo do Brasil: município (malha IBGE) onde ele cai e,
    se estiver fora do município informado, a distância (m) até o limite desse município."""
    q = cfg["qualidade"]
    malha = caminho(q["malha_municipal"])
    if not malha.exists():
        sys.exit(f"ERRO: malha municipal não encontrada: {malha} (ver docs/fontes_referencias.md)")
    cc, cn, cu = q.get("malha_coluna_codigo", "CD_MUN"), q.get("malha_coluna_nome", "NM_MUN"), q.get("malha_coluna_uf", "SIGLA_UF")
    meta, tm = pyogrio.read_arrow(malha, columns=[cc, cn, cu])
    geoms = shapely.from_wkb(tm[meta.get("geometry_name") or "wkb_geometry"].to_numpy(zero_copy_only=False))
    codigos = np.array([str(c) for c in tm[cc].to_pylist()], dtype=object)
    nomes = np.array([f"{n} - {u}" for n, u in zip(tm[cn].to_pylist(), tm[cu].to_pylist())], dtype=object)
    pos = {c: i for i, c in enumerate(codigos)}

    pts = con.execute(f'SELECT _ordem, lat, lon, "{col_ibge}"::VARCHAR FROM base '
                      f"WHERE lat IS NOT NULL AND lon IS NOT NULL AND {dentro}").fetchall()
    ordem = np.array([r[0] for r in pts], dtype=np.int64)
    lat = np.array([r[1] for r in pts]); lon = np.array([r[2] for r in pts])
    informado = np.array([r[3] for r in pts], dtype=object)
    pontos = shapely.points(lon, lat)
    ip, ig = shapely.STRtree(geoms).query(pontos, predicate="intersects")
    cod_ponto = np.full(len(pts), None, dtype=object)
    cod_ponto[ip] = codigos[ig]
    dentro_inf = np.zeros(len(pts), bool)
    dentro_inf[ip[codigos[ig] == informado[ip]]] = True  # ponto na borda de 2 municípios: vale o informado
    cod_ponto[dentro_inf] = informado[dentro_inf]

    dist = np.full(len(pts), np.nan)
    idx_inf = np.array([pos.get(c, -1) for c in informado])
    fora = ~dentro_inf & (idx_inf >= 0)
    if fora.any():
        linhas = shapely.shortest_line(pontos[fora], geoms[idx_inf[fora]])
        fim = shapely.get_point(linhas, 1)
        _, _, d = Geod(ellps="GRS80").inv(lon[fora], lat[fora], shapely.get_x(fim), shapely.get_y(fim))
        dist[fora] = np.round(d, 0)
    nome_ponto = np.full(len(pts), None, dtype=object)
    so_fora = ~dentro_inf & np.array([c is not None for c in cod_ponto])
    nome_ponto[so_fora] = nomes[[pos[c] for c in cod_ponto[so_fora]]]
    print(f"  malha {malha.name}: {len(pts)} pontos testados; {int(dentro_inf.sum())} no município informado; "
          f"{int(fora.sum())} fora; {int((idx_inf < 0).sum())} com código ausente da malha", file=sys.stderr)
    return pa.table({"_ordem": ordem, "CO_IBGE_PONTO": pa.array(cod_ponto, pa.string()),
                     "NO_MUNICIPIO_PONTO": pa.array(nome_ponto, pa.string()),
                     "DIST_LIMITE_MUN_M": pa.array(dist, pa.float64(), from_pandas=True)})


def escrever_saidas(con, cfg) -> dict:
    col = cfg["colunas"]
    lat_out, lon_out = col.get("latitude_saida", col["latitude"]), col.get("longitude_saida", col["longitude"])
    s = cfg["saida"]
    pq, fgb = caminho(s["parquet"]), caminho(s["pontos"])
    pq.parent.mkdir(parents=True, exist_ok=True)
    fgb.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"COPY publico TO {sql_str(pq.as_posix())} (FORMAT parquet, COMPRESSION zstd)")

    tab = con.sql(
        f"SELECT * FROM publico WHERE {ident(lat_out)} IS NOT NULL AND {ident(lon_out)} IS NOT NULL"
    ).to_arrow_table()
    # Timestamps -> texto ISO (FlatGeobuf/MVT lidam melhor com string).
    cols = []
    for nome in tab.column_names:
        a = tab[nome]
        if pa.types.is_timestamp(a.type):
            a = pc.strftime(a, format="%Y-%m-%d")
        cols.append(a)
    tab = pa.table(cols, names=tab.column_names)
    x = tab[lon_out].to_numpy()
    y = tab[lat_out].to_numpy()
    wkb = np.zeros(len(x), dtype=[("o", "u1"), ("t", "<u4"), ("x", "<f8"), ("y", "<f8")])
    wkb["o"], wkb["t"], wkb["x"], wkb["y"] = 1, 1, x, y
    fixo = pa.Array.from_buffers(pa.binary(21), len(wkb), [None, pa.py_buffer(wkb.tobytes())])
    geom = pc.cast(fixo, pa.binary())
    tab = tab.append_column("geometry", geom)
    if fgb.exists():
        fgb.unlink()
    pyogrio.write_arrow(tab, fgb, driver="FlatGeobuf", layer="cisternas",
                        geometry_name="geometry", geometry_type="Point", crs="EPSG:4326")
    return {"linhas_parquet": con.execute("SELECT count(*) FROM publico").fetchall()[0][0],
            "pontos_fgb": tab.num_rows}


def verificar_privacidade(cfg) -> list[str]:
    """Verifica todas as saídas públicas existentes. Retorna lista de falhas."""
    pessoais = {c.upper() for c in cfg["colunas"]["pessoais"]}
    s = cfg["saida"]
    falhas = []
    con = duckdb.connect()
    con.create_function("cpf_valido", cpf_valido, ["VARCHAR"], "BOOLEAN")

    def checar_tabela(nome: str, rel: str, colunas: list[tuple[str, str]]):
        for c, _ in colunas:
            if c.upper() in pessoais:
                falhas.append(f"{nome}: coluna pessoal presente ({c})")
        for c, t in colunas:
            if t.upper().startswith(("VARCHAR", "BIGINT", "INTEGER", "HUGEINT", "UBIGINT", "DECIMAL")):
                n = con.execute(
                    f"SELECT count(*) FROM {rel} WHERE regexp_full_match(trim({ident(c)}::VARCHAR), "
                    f"'[0-9]{{11}}|[0-9]{{3}}\\.[0-9]{{3}}\\.[0-9]{{3}}-[0-9]{{2}}') "
                    f"AND cpf_valido({ident(c)}::VARCHAR)").fetchall()[0][0]
                if n:
                    falhas.append(f"{nome}: coluna {c} tem {n} valores com formato de CPF válido")

    pq = caminho(s["parquet"])
    if pq.exists():
        rel = f"read_parquet({sql_str(pq.as_posix())})"
        checar_tabela(pq.name, rel, [(r[0], r[1]) for r in con.execute(f"DESCRIBE SELECT * FROM {rel}").fetchall()])
    fgb = caminho(s["pontos"])
    if fgb.exists():
        _, t = pyogrio.read_arrow(fgb)
        con.register("fgb", t.drop_columns([n for n in t.column_names if n in ("geometry", "wkb_geometry")]))
        checar_tabela(fgb.name, "fgb", [(r[0], r[1]) for r in con.execute("DESCRIBE fgb").fetchall()])
    pm = caminho(s["pmtiles"])
    if pm.exists():
        for camada, _ in pyogrio.list_layers(pm):
            info = pyogrio.read_info(pm, layer=camada)
            for c in info["fields"]:
                if c.upper() in pessoais:
                    falhas.append(f"{pm.name}: coluna pessoal presente ({c})")
    return falhas


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=str(RAIZ / "pipeline" / "config.toml"))
    ap.add_argument("--entrada", help="arquivo de entrada (sobrepõe [entrada].arquivo do config)")
    ap.add_argument("--so-verificar", action="store_true", help="só roda a verificação de privacidade")
    args = ap.parse_args()
    cfg = carregar_config(args)

    if not args.so_verificar:
        t0 = time.time()
        con = duckdb.connect()
        ler_entrada(con, cfg)
        categorias = montar_publico(con, cfg)
        res = escrever_saidas(con, cfg)
        res["qualidade_coord"] = dict(con.execute(
            "SELECT QUALIDADE_COORD, count(*) FROM publico GROUP BY 1 ORDER BY 2 DESC").fetchall())
        res["flags"] = dict(zip(
            [c for c in con.sql("SELECT * FROM publico LIMIT 0").to_arrow_table().column_names if c.startswith("FLAG_")],
            con.execute("SELECT " + ", ".join(
                f"count(*) FILTER (WHERE {c})" for c in con.sql("SELECT * FROM publico LIMIT 0").to_arrow_table().column_names
                if c.startswith("FLAG_")) + " FROM publico").fetchall()[0]))
        res["pontos_com_mais_de_um_problema"] = con.execute(
            "SELECT count(*) FROM publico WHERE N_PROBLEMAS_COORD > 1").fetchall()[0][0]
        res["colunas_publicadas"] = con.sql("SELECT * FROM publico LIMIT 0").to_arrow_table().column_names
        res["categorias"] = categorias
        res["segundos"] = round(time.time() - t0, 1)
        print(json.dumps(res, ensure_ascii=False, indent=1))

    falhas = verificar_privacidade(cfg)
    if falhas:
        print("VERIFICAÇÃO DE PRIVACIDADE: FALHOU")
        for f in falhas:
            print("  -", f)
        sys.exit(1)
    print("VERIFICAÇÃO DE PRIVACIDADE: OK (nenhuma coluna pessoal; nenhum valor com formato de CPF válido)")


if __name__ == "__main__":
    main()
