r"""
08_gerar_unidades_territoriais.py — Unidades territoriais especiais (UC e TI) para o filtro do site.

Entradas (nada pessoal):
  - lista de unidades do SIG Cisternas (TB_UNIDADE_TERRITORIAL + TB_TIPO_UNIDADE_TERRITORIAL),
    em [referencias.unidades] do config.toml;
  - poligonais oficiais abertas:
      Terras Indígenas: FUNAI (GeoServer, camada tis_poligonais);
      FLONA, RESEX e RDS: Cadastro Nacional de Unidades de Conservação (CNUC/MMA), licença CC-BY;
      Comunidades quilombolas: IBGE, Censo 2022, territórios oficialmente delimitados (INCRA inacessível);
    (ver docs/fontes_referencias.md);
  - parquet público ([saida].parquet) e site/data/resumo.json (gerado pelo 04: dá os índices do cubo).

Como um ponto entra numa unidade:
  - unidade COM poligonal: o ponto cai dentro da poligonal oficial. Só contam coordenadas utilizáveis e
    coerentes com o município informado (não marcadas como "fora do município" além da tolerância);
  - unidade SEM poligonal oficial disponível: o registro informa a unidade no campo
    NO_UNIDADE_TERRITORIAL_ESPECIAL (inclui registros sem coordenada).

Saídas (em site/data/):
  unidades.json            tipos e unidades (nome, tipo, UFs, nº de tecnologias, bbox, fonte) e a descrição do cubo
  unidades_cubo.bin.gz     contagens no mesmo formato do cubo.bin.gz + coluna "ut" (índice da unidade;
                           índices >= nº de unidades = "todas as unidades do tipo t", sem contar duas vezes)
  unidades_ids.json        IDs (ID_TEC_SOC_CONSTRUIDA) dos pontos de cada unidade/tipo, para o filtro do mapa
  unidades/<id>.geojson    poligonal simplificada (~30 m) de cada unidade
  unidades/tipo_<t>.geojson contornos simplificados (~300 m) de todas as unidades de um tipo

Rode DEPOIS do 04 (usa os índices de resumo.json):
    .venv\Scripts\python pipeline\08_gerar_unidades_territoriais.py
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import re
import sys
import tomllib
import unicodedata
from collections import defaultdict
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
import pyogrio
import shapely

RAIZ = Path(__file__).resolve().parents[1]
SAIDA = RAIZ / "site" / "data"
DIA0 = date(2000, 1, 1)
LAT_MERC = 85.0511
TOL_UNIDADE = 0.0003   # graus (~30 m): poligonal da unidade selecionada
TOL_TIPO = 0.003       # graus (~300 m): contornos de todas as unidades de um tipo
UF_SIGLA = {
    "RONDONIA": "RO", "ACRE": "AC", "AMAZONAS": "AM", "RORAIMA": "RR", "PARA": "PA", "AMAPA": "AP",
    "TOCANTINS": "TO", "MARANHAO": "MA", "PIAUI": "PI", "CEARA": "CE", "RIO GRANDE DO NORTE": "RN",
    "PARAIBA": "PB", "PERNAMBUCO": "PE", "ALAGOAS": "AL", "SERGIPE": "SE", "BAHIA": "BA",
    "MINAS GERAIS": "MG", "ESPIRITO SANTO": "ES", "RIO DE JANEIRO": "RJ", "SAO PAULO": "SP",
    "PARANA": "PR", "SANTA CATARINA": "SC", "RIO GRANDE DO SUL": "RS", "MATO GROSSO DO SUL": "MS",
    "MATO GROSSO": "MT", "GOIAS": "GO", "DISTRITO FEDERAL": "DF",
}
# Tipo do SIG -> categoria do CNUC (o tipo 5 vem da FUNAI; o 1, quilombola, ainda não tem fonte acessível).
CATEGORIA_CNUC = {2: "Floresta", 3: "Reserva de Desenvolvimento Sustentável", 4: "Reserva Extrativista"}
PREFIXO = re.compile(r"^(FLORESTA NACIONAL|RESERVA EXTRATIVISTA( MARINHA)?|RESERVA (ESTADUAL )?DE DESENVOLVIMENTO "
                     r"SUSTENTAVEL|RDS|RESEX|FLONA|TERRA INDIGENA)\b")
VAZIAS = {"DE", "DO", "DA", "DOS", "DAS", "E", "D", "ESTADUAL", "MUNICIPAL", "MARINHA"}


def caminho(p: str | Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else RAIZ / p


def norm(s: str | None) -> str:
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").upper()
    return re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9 ]", " ", s)).strip()


def chave(s: str | None) -> str:
    """Nome sem a categoria e sem palavras vazias: "Floresta Nacional do Araripe-Apodi" -> "ARARIPE APODI"."""
    s = PREFIXO.sub("", norm(s)).strip()
    return " ".join(w for w in s.split() if w not in VAZIAS)


def ler_shp(arq: Path, colunas: list[str]):
    meta, _, geom, campos = pyogrio.raw.read(arq, columns=colunas)
    nomes = list(meta["fields"])
    linhas = [dict(zip(nomes, vals)) for vals in zip(*[c.tolist() for c in campos])]
    return linhas, shapely.from_wkb(geom)


def ufs_de(texto: str | None) -> list[str]:
    out = []
    for parte in re.split(r"[,;/]", texto or ""):
        p = norm(parte)
        s = p if len(p) == 2 else UF_SIGLA.get(p)
        if s and s not in out:
            out.append(s)
    return out


def geojson_feature(geom, props, tol, casas=5) -> dict:
    g = shapely.make_valid(shapely.simplify(geom, tol, preserve_topology=True))
    g = shapely.set_precision(g, 10 ** -casas)
    if g.geom_type == "GeometryCollection":
        g = shapely.union_all([x for x in g.geoms if x.geom_type in ("Polygon", "MultiPolygon")])
    return {"type": "Feature", "properties": props, "geometry": json.loads(shapely.to_geojson(g))}


def cpf_valido(s: str) -> bool:
    if len(s) != 11 or not s.isdigit() or s == s[0] * 11:
        return False
    d = [int(x) for x in s]
    return all((sum(d[j] * (i + 1 - j) for j in range(i)) * 10) % 11 % 10 == d[i] for i in (9, 10))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(RAIZ / "pipeline" / "config.toml"))
    args = ap.parse_args()
    cfg = tomllib.loads(caminho(args.config).read_text(encoding="utf-8"))
    ref = cfg["referencias"]["unidades"]
    col = cfg["colunas"]
    lat, lon = col.get("latitude_saida", col["latitude"]), col.get("longitude_saida", col["longitude"])
    TOL = float(cfg["qualidade"].get("tolerancia_divisa_m", 1000))
    pq = caminho(cfg["saida"]["parquet"]).as_posix()
    resumo = json.loads((SAIDA / "resumo.json").read_text(encoding="utf-8"))

    # ---- Lista do SIG ---------------------------------------------------------
    leia = lambda p: list(csv.DictReader(caminho(p).open(encoding="utf-8-sig")))  # noqa: E731
    tipos = {int(r["PK_TIPO_UNID_TERRITORIAL"]): r["NO_TIPO_UNID_TERRITORIAL"].strip() for r in leia(ref["tipo"])}
    sig = [r for r in leia(ref["unidade"]) if r["ST_SITUACAO"].strip().upper() == "S"]

    # ---- Poligonais oficiais --------------------------------------------------
    ti, ti_geom = ler_shp(caminho(ref["funai"]), ["terrai_cod", "terrai_nom", "uf_sigla", "fase_ti"])
    uc, uc_geom = ler_shp(caminho(ref["cnuc"]), ["cd_cnuc", "nome_uc", "categoria", "esfera", "uf"])
    # Quilombolas: territórios oficialmente delimitados do IBGE (Censo 2022), já que o INCRA não respondeu.
    tq, tq_geom = (ler_shp(caminho(ref["ibge_quilombolas"]), ["SG_UF", "COD_TQ", "NOM_TQ", "STATUS"])
                   if ref.get("ibge_quilombolas") else ([], []))
    por_chave_tq = defaultdict(list)
    for i, r in enumerate(tq):
        por_chave_tq[chave(r["NOM_TQ"])].append(i)
    # Nome no SIG -> nome na fonte, quando diferem (conferido pelos pontos; ver config.toml).
    apelidos = {chave(k): chave(v) for k, v in ref.get("apelidos", {}).items()}
    por_chave_ti, por_chave_uc = defaultdict(list), defaultdict(list)
    for i, r in enumerate(ti):
        por_chave_ti[chave(r["terrai_nom"])].append(i)
    for i, r in enumerate(uc):
        por_chave_uc[(r["categoria"], chave(r["nome_uc"]))].append(i)

    unidades, geoms, sem_poligonal, tq_usados = [], [], [], set()
    for r in sorted(sig, key=lambda r: (int(r["FK_TIPO_UNID_TERRITORIAL"]), norm(r["NO_UNIDADE_TERRITORIAL"]))):
        t = int(r["FK_TIPO_UNID_TERRITORIAL"])
        nome = re.sub(r"\s+", " ", r["NO_UNIDADE_TERRITORIAL"]).strip()
        k = apelidos.get(chave(nome), chave(nome))
        u = {"id": int(r["PK_UNIDADE_TERRITORIAL"]), "tipo": t, "nome": nome,
             "sigla": re.sub(r"\s+", " ", r["SG_UNIDADE_TERRITORIAL"]).strip()}
        if t == 5:
            cand, fonte, linhas, gs = por_chave_ti.get(k, []), "FUNAI", ti, ti_geom
        elif t in CATEGORIA_CNUC:
            cand, fonte, linhas, gs = por_chave_uc.get((CATEGORIA_CNUC[t], k), []), "CNUC/MMA", uc, uc_geom
        else:
            cand, fonte, linhas, gs = por_chave_tq.get(k, []), "IBGE (Censo 2022)", tq, tq_geom
        if len(cand) > 1 and t != 5:
            # Ex.: RESEX "Rio Cautário" (estadual) x "do Rio do Cautário" (federal): desempata pelo nome completo.
            exato = [i for i in cand if norm(linhas[i]["nome_uc"]) == norm(nome)]
            nomes = {norm(linhas[i]["nome_uc"]) for i in cand}
            if exato:
                cand = exato
            elif len(nomes) > 1:
                print(f"AVISO: {nome}: {len(cand)} poligonais candidatas com nomes diferentes; unidas.")
        if cand:
            # TI em mais de uma fase (ex.: área regularizada + ampliação declarada): une as poligonais.
            g = shapely.make_valid(shapely.union_all([gs[i] for i in cand]))
            ufs = []
            for i in cand:
                for s in ufs_de(linhas[i]["uf_sigla" if t == 5 else "SG_UF" if t == 1 else "uf"]):
                    if s not in ufs:
                        ufs.append(s)
            u.update(fonte=fonte, ufs=ufs, poligonal=True)
            if t == 1:
                u["fase"] = ", ".join(sorted({linhas[i]["STATUS"].capitalize() for i in cand}))
                u["nome_fonte"] = linhas[cand[0]]["NOM_TQ"]
            elif t == 5:
                u["fase"] = ", ".join(sorted({linhas[i]["fase_ti"] for i in cand}))
            else:
                u["esfera"] = ", ".join(sorted({linhas[i]["esfera"] for i in cand}))
            geoms.append(g)
        else:
            u.update(fonte=None, ufs=[], poligonal=False)
            geoms.append(None)
            sem_poligonal.append(u)
        if t == 1 and cand:
            tq_usados.update(cand)
        unidades.append(u)
    # Territórios quilombolas do IBGE que não estão na lista do SIG (decisão do usuário, 06/12/2026):
    # entram no tipo 1 com id "ibge-<COD_TQ>" e origem "IBGE".
    if ref.get("incluir_todos_quilombolas_ibge") and 1 in tipos:
        extras = sorted((i for i in range(len(tq)) if i not in tq_usados), key=lambda i: norm(tq[i]["NOM_TQ"]))
        for i in extras:
            r = tq[i]
            unidades.append({"id": f"ibge-{r['COD_TQ']}", "tipo": 1, "nome": re.sub(r"\s+", " ", r["NOM_TQ"]).strip(),
                             "sigla": "", "fonte": "IBGE (Censo 2022)", "ufs": ufs_de(r["SG_UF"]), "poligonal": True,
                             "fase": r["STATUS"].capitalize(), "origem": "IBGE"})
            geoms.append(shapely.make_valid(tq_geom[i]))
        # Ordem da lista: por tipo e nome.
        ordem = sorted(range(len(unidades)), key=lambda j: (unidades[j]["tipo"], norm(unidades[j]["nome"])))
        unidades = [unidades[j] for j in ordem]
        geoms = [geoms[j] for j in ordem]
    NU = len(unidades)

    # ---- Pontos ---------------------------------------------------------------
    con = duckdb.connect()
    con.execute(f"""
        CREATE TABLE p AS SELECT
          ID_TEC_SOC_CONSTRUIDA AS id, CO_IBGE AS cod, NU_MODELO_TECNOLOGIA AS modelo,
          SG_ENTIDADE_PARCEIRA AS parceira, NU_CONTRATO || '/' || ANO_CONTRATO::VARCHAR AS contrato,
          SG_ENTIDADE_EXECUTORA AS executora, NO_COMUNIDADE AS comunidade,
          date_diff('day', DATE '{DIA0}', coalesce(DT_FIM_CONSTR, DT_INICIO_CONSTR)::DATE) AS dia,
          CASE WHEN NOT ("{lat}" IS NOT NULL AND "{lon}" IS NOT NULL AND abs("{lat}") <= {LAT_MERC} AND abs("{lon}") <= 180) THEN 0
               WHEN CO_IBGE_PONTO = CO_IBGE OR coalesce(DIST_LIMITE_MUN_M, 1e12) <= {TOL} THEN 1
               ELSE 2 END AS mapa,
          "{lat}" AS lat, "{lon}" AS lon, NO_UNIDADE_TERRITORIAL_ESPECIAL AS ut_decl
        FROM read_parquet('{pq}')""")
    con.execute("CREATE TABLE pt AS SELECT row_number() OVER () - 1 AS r, * FROM p")
    arr = con.execute("SELECT lat, lon, mapa FROM pt ORDER BY r").fetchnumpy()
    lat_a, lon_a, mapa_a = (np.asarray(arr[c]) for c in ("lat", "lon", "mapa"))
    # Só pontos com coordenada utilizável E coerente com o município informado (mapa = 1). Um ponto
    # "fora do município" além da tolerância tem coordenada suspeita (ex.: pontos do CE deslocados para o
    # AM/AC): não serve para dizer que a tecnologia está dentro de uma TI ou UC.
    com_coord = mapa_a == 1
    pts = shapely.points(np.where(com_coord, lon_a, 0.0), np.where(com_coord, lat_a, 0.0))

    # Ponto-em-polígono (STRtree): pares (linha, unidade).
    com_geom = [i for i, g in enumerate(geoms) if g is not None]
    arvore = shapely.STRtree([geoms[i] for i in com_geom])
    idx_pt, idx_g = arvore.query(pts[com_coord], predicate="intersects")
    linhas_coord = np.nonzero(com_coord)[0]
    pares = set(zip(linhas_coord[idx_pt].tolist(), [com_geom[j] for j in idx_g.tolist()]))
    # Unidades sem poligonal: pelo campo informado no registro.
    if sem_poligonal:
        por_nome = {chave(u["nome"]): unidades.index(u) for u in sem_poligonal}
        for r, decl in con.execute("SELECT r, ut_decl FROM pt WHERE ut_decl IS NOT NULL").fetchall():
            j = por_nome.get(chave(decl))
            if j is not None:
                pares.add((r, j))
    # "Todas do tipo t": cada linha uma vez só por tipo (TIs/UCs podem se sobrepor).
    tipos_ord = sorted(tipos)
    pares |= {(r, NU + tipos_ord.index(unidades[j]["tipo"])) for r, j in list(pares)}
    con.execute("CREATE TABLE ut (r BIGINT, ut INTEGER)")
    if pares:
        con.executemany("INSERT INTO ut VALUES (?, ?)", sorted(pares))

    # ---- Índices do cubo principal (resumo.json do 04) ----------------------------
    mun_idx = {m["cod"]: i for i, m in enumerate(resumo["municipios"])}
    mod_idx = {m["cod"]: i for i, m in enumerate(resumo["modelos"])}
    con_idx = {(c["contrato"], c["executora"], c["parceira"]): i for i, c in enumerate(resumo["contratos"])}
    com_idx = {}
    for m in resumo["municipios"]:
        d = com_idx.setdefault(m["cod"], {})
        for i, c in enumerate(m["comunidades"]):
            for v in ([c] if isinstance(c, str) else c[1]):
                d[v] = i + 1

    linhas = con.execute("""SELECT ut.ut, p.cod, p.modelo, p.parceira, p.contrato, p.executora, p.dia, p.comunidade,
                                   p.mapa, count(*)
                            FROM ut JOIN pt p USING (r) GROUP BY ALL""").fetchall()
    n = len(linhas)
    a = {k: np.empty(n, t) for k, t in (("ut", "<u2"), ("mun", "<u2"), ("contrato", "<u2"), ("dia", "<u2"),
                                          ("com", "<u2"), ("n", "<u2"), ("parceria", "<u2"), ("modelo", "u1"),
                                          ("mapa", "u1"))}
    for i, (u_, cod, mo, pa_, ct, ex, dia, cm, mp, k) in enumerate(linhas):
        ci = con_idx[(ct, ex, pa_)]
        a["ut"][i] = u_; a["mun"][i] = mun_idx[cod]; a["modelo"][i] = mod_idx[mo]
        a["contrato"][i] = ci; a["parceria"][i] = resumo["contratos"][ci]["parceria"]
        a["dia"][i] = dia; a["mapa"][i] = mp; a["n"][i] = k
        a["com"][i] = com_idx.get(cod, {}).get(cm, 0) if cm is not None else 0
    ordem = np.lexsort((a["dia"], a["ut"]))
    nomes_cols = ["ut", "mun", "contrato", "dia", "com", "n", "parceria", "modelo", "mapa"]
    binario = b"".join(a[c][ordem].tobytes() for c in nomes_cols)

    # Totais e IDs por unidade (IDs só dos pontos que estão no mapa: mapa >= 1).
    tot = defaultdict(lambda: [0, 0])
    for u_, k, km in con.execute("""SELECT ut, count(*), count(*) FILTER (WHERE p.mapa >= 1)
                                     FROM ut JOIN pt p USING (r) GROUP BY 1""").fetchall():
        tot[u_] = [k, km]
    ids = defaultdict(list)
    for u_, i in con.execute("""SELECT ut, p.id FROM ut JOIN pt p USING (r) WHERE p.mapa >= 1 ORDER BY 1, 2""").fetchall():
        ids[u_].append(int(i))
    # UFs e bbox de unidades sem poligonal: dos próprios pontos.
    for j, u in enumerate(unidades):
        u["n"], u["n_mapa"] = tot[j]
        if u["poligonal"]:
            x0, y0, x1, y1 = shapely.bounds(geoms[j]).tolist()
            u["bbox"] = [round(x0, 4), round(y0, 4), round(x1, 4), round(y1, 4)]
        else:
            b = con.execute(f"""SELECT min(lon), min(lat), max(lon), max(lat) FROM ut JOIN pt p USING (r)
                                WHERE ut = {j} AND p.mapa = 1""").fetchone()
            u["bbox"] = [round(v, 4) for v in b] if b[0] is not None else None
            sigla_uf = {x["cod"]: x["sigla"] for x in resumo["ufs"]}
            u["ufs"] = sorted({sigla_uf[c] for (c,) in con.execute(f"""SELECT DISTINCT substr(cod, 1, 2)
                               FROM ut JOIN pt p USING (r) WHERE ut = {j}""").fetchall() if c in sigla_uf})

    saida = {
        "gerado_de": Path(pq).name,
        "fontes": {
            "FUNAI": "Terras Indígenas — FUNAI, GeoServer (camada tis_poligonais)",
            "IBGE (Censo 2022)": "Territórios quilombolas oficialmente delimitados — IBGE, Censo 2022 (2ª apuração, 22/12/2023)",
            "CNUC/MMA": f"Unidades de Conservação — CNUC/MMA ({caminho(ref['cnuc']).stem}), CC-BY",
        },
        "criterio": "Com poligonal: ponto dentro da poligonal oficial. Sem poligonal: unidade informada no registro.",
        "tipos": [{"cod": t, "nome": tipos[t], "ut": NU + i, "unidades": sum(u["tipo"] == t for u in unidades),
                   "n": tot[NU + i][0], "n_mapa": tot[NU + i][1]} for i, t in enumerate(tipos_ord)],
        "unidades": unidades,
        "cubo": {"arquivo": "unidades_cubo.bin.gz", "linhas": n,
                 "colunas": [[c, a[c].dtype.str.lstrip("<|")] for c in nomes_cols]},
    }
    texto = json.dumps(saida, ensure_ascii=False, separators=(",", ":"))
    texto_ids = json.dumps({str(k): v for k, v in sorted(ids.items())}, separators=(",", ":"))

    # ---- Poligonais simplificadas ---------------------------------------------
    pasta = SAIDA / "unidades"
    pasta.mkdir(parents=True, exist_ok=True)
    por_tipo = defaultdict(list)
    for j, u in enumerate(unidades):
        if not u["poligonal"]:
            continue
        props = {"i": j, "id": u["id"], "nome": u["nome"]}
        f = geojson_feature(geoms[j], props, TOL_UNIDADE)
        (pasta / f"{u['id']}.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": [f]},
                                                             separators=(",", ":")), encoding="utf-8")
        por_tipo[u["tipo"]].append(geojson_feature(geoms[j], props | {"n": u["n"]}, TOL_TIPO, 4))
    for t, fs in por_tipo.items():
        (pasta / f"tipo_{t}.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": fs},
                                                            ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # ---- Verificação de privacidade -------------------------------------------
    suspeitos = [m for m in re.findall(r"(?<!\d)\d{11}(?!\d)", texto) if cpf_valido(m)]
    proibidos = [c for c in col["pessoais"] if c in texto]
    if suspeitos or proibidos:
        print(f"FALHOU: {len(suspeitos)} valores com formato de CPF válido; colunas pessoais citadas: {proibidos}")
        sys.exit(1)

    (SAIDA / "unidades.json").write_text(texto, encoding="utf-8")
    (SAIDA / "unidades_ids.json").write_text(texto_ids, encoding="utf-8")
    (SAIDA / "unidades_cubo.bin.gz").write_bytes(gzip.compress(binario, 9))
    print(json.dumps({
        "unidades": NU, "com_poligonal": sum(u["poligonal"] for u in unidades),
        "sem_poligonal": [f"{u['nome']} ({tipos[u['tipo']]}, {u['n']} tecnologias pelo campo informado)" for u in sem_poligonal],
        "tipos": [(x["nome"], x["unidades"], x["n"]) for x in saida["tipos"]],
        "unidades_com_tecnologias": sum(u["n"] > 0 for u in unidades),
        "linhas_cubo": n, "bytes_unidades_json": len(texto.encode()), "bytes_ids": len(texto_ids),
        "bytes_cubo_gz": (SAIDA / "unidades_cubo.bin.gz").stat().st_size,
        "maiores": sorted(((u["n"], u["nome"]) for u in unidades), reverse=True)[:15],
    }, ensure_ascii=False, indent=1))
    print("VERIFICAÇÃO DE PRIVACIDADE: OK")


if __name__ == "__main__":
    main()
