"""
01_perfil_csv.py — Perfil de qualidade do CSV bruto de tecnologias sociais (Programa Cisternas).

LGPD: este script NÃO imprime nem grava valores de campos pessoais. Para eles só
calcula métricas agregadas (nulos, distintos, padrão de formato, validade de dígito
verificador). Arquivos intermediários vão para dados/processados_privado/.

Uso (na raiz do projeto, com o venv ativo):
    .venv\\Scripts\\python pipeline\\01_perfil_csv.py [caminho_do_csv]

Saídas:
    dados/processados_privado/_perfil_tmp.parquet   (cópia colunar temporária — privada)
    dados/processados_privado/perfil_csv.json       (somente agregados)
"""
from __future__ import annotations

import collections
import csv
import json
import sys
from datetime import date
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
PADRAO_CSV = RAIZ / "dados" / "brutos_privado" / (
    "_WITH_RESP_FAMILIAR_FORMATO_AS_SELECT_TCB_PK_TEC_CONSTR_BENEF_TC_202612021132.csv"
)
SAIDA_DIR = RAIZ / "dados" / "processados_privado"
DATA_REF = date(2026, 12, 2)  # data da extração

# Classificação LGPD — PESSOAL nunca tem valores exibidos.
PESSOAL = {
    "ID_BENEFICIARIO", "NO_BENEFICIARIO", "NU_CPF", "CO_FAMILIAR_FAM",
    "NU_NIS_BENEFICIARIO", "TP_SEXO",
}
SENSIVEL = {
    "NO_COMUNIDADE", "ID_TEC_SOC_CONSTRUIDA", "NU_TECNOLOGIA_PARCERIA",
    "GE_LATITUDE", "GE_LONGITUDE", "DT_INFO", "DT_REGISTRO", "DT_CRIACAO",
    "QT_PESSOA_FAMILIA", "LOGRADOURO_ESCOLA", "ID_ESCOLA_BENEFICIARIA",
}
# Colunas cujos valores mais frequentes podem ser mostrados (não pessoais).
TOP_OK = [
    "SG_UF", "NO_MUNICIPIO", "TIPO_COMUNIDADE", "NU_MODELO_TECNOLOGIA", "SG_TECNOLOGIA",
    "NO_TIPO_USO", "NO_TIPO_FINALIDADE", "ST_SERVICO_ACOMP_FAMILIAR", "TIPO_PARCEIRO",
    "NU_INSTRUMENTO", "ANO_INSTRUMENTO", "SG_ENTIDADE_PARCEIRA", "NU_CONTRATO",
    "ANO_CONTRATO", "SG_ENTIDADE_EXECUTORA", "NO_UNIDADE_TERRITORIAL_ESPECIAL",
    "ST_TECNOLOGIA_ESCOLAR", "DH_GERACAO",
]
DATAS = ["DT_INICIO_CONSTR", "DT_FIM_CONSTR", "DT_INFO", "DT_REGISTRO", "DT_CRIACAO"]

# Expressão SQL que reduz um valor ao seu "formato" (9 = dígito, A = palavra).
FORMATO = (
    "regexp_replace(regexp_replace(regexp_replace({c},'[0-9]','9','g'),"
    "'[A-Za-zÀ-ÿ]+','A','g'),' +',' ','g')"
)


def classe(c: str) -> str:
    if c in PESSOAL:
        return "PESSOAL"
    if c in SENSIVEL:
        return "SENSÍVEL/AVALIAR"
    return "PÚBLICO"


def estrutura(csv_path: Path) -> dict:
    """Separador, codificação, BOM, fim de linha, nº de campos por registro."""
    with open(csv_path, "rb") as f:
        inicio = f.read(1_000_000)
    cab = inicio.split(b"\n", 1)[0]
    seps = {s: cab.count(s.encode()) for s in [",", ";", "\t", "|"]}
    linhas_fis = crlf = utf8_inval = 0
    with open(csv_path, "rb") as f:
        for ln in f:
            linhas_fis += 1
            crlf += ln.endswith(b"\r\n")
            try:
                ln.decode("utf-8")
            except UnicodeDecodeError:
                utf8_inval += 1
    dist = collections.Counter()
    multilinha = registros = 0
    with open(csv_path, newline="", encoding="utf-8", errors="replace") as f:
        for row in csv.reader(f):
            registros += 1
            dist[len(row)] += 1
            if any("\n" in v or "\r" in v for v in row):
                multilinha += 1
    return {
        "tamanho_bytes": csv_path.stat().st_size,
        "bom_utf8": inicio.startswith(b"\xef\xbb\xbf"),
        "separador_contagem_no_cabecalho": seps,
        "aspas_duplas_no_inicio": inicio.count(b'"') > 0,
        "linhas_fisicas": linhas_fis,
        "linhas_crlf": crlf,
        "linhas_utf8_invalidas": utf8_inval,
        "registros_incl_cabecalho": registros,
        "distribuicao_n_campos": dict(dist),
        "registros_com_quebra_de_linha_embutida": multilinha,
    }


def main() -> None:
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else PADRAO_CSV
    SAIDA_DIR.mkdir(parents=True, exist_ok=True)
    pq = SAIDA_DIR / "_perfil_tmp.parquet"
    res: dict = {"arquivo": csv_path.name, "estrutura": estrutura(csv_path)}

    con = duckdb.connect()
    con.create_function("cpf_ok", _cpf_ok, ["VARCHAR"], "BOOLEAN")
    con.create_function("nis_ok", _nis_ok, ["VARCHAR"], "BOOLEAN")
    con.execute(
        f"""COPY (SELECT * FROM read_csv('{csv_path.as_posix()}', delim=',', quote='"',
            escape='"', header=true, all_varchar=true, strict_mode=true))
            TO '{pq.as_posix()}' (FORMAT parquet)"""
    )
    con.execute(f"CREATE VIEW t AS SELECT * FROM '{pq.as_posix()}'")
    n = con.execute("SELECT count(*) FROM t").fetchone()[0]
    res["linhas_dados"] = n
    cols = [r[0] for r in con.execute("DESCRIBE t").fetchall()]
    q = lambda sql: con.execute(sql).fetchall()  # noqa: E731
    one = lambda sql: con.execute(sql).fetchone()  # noqa: E731

    # ---- Perfil por campo -------------------------------------------------
    campos = []
    for c in cols:
        qc = f'"{c}"'
        nulos, vazios, distintos = one(
            f"SELECT count(*) FILTER (WHERE {qc} IS NULL), "
            f"count(*) FILTER (WHERE trim({qc})=''), count(DISTINCT {qc}) FROM t"
        )
        fmts = q(
            f"SELECT {FORMATO.format(c=qc)} f, count(*) k FROM t WHERE {qc} IS NOT NULL "
            f"GROUP BY 1 ORDER BY 2 DESC LIMIT 5"
        )
        # Para campos com palavras, o formato colapsado não revela conteúdo; mesmo
        # assim, para PESSOAL só guardamos formato numérico/estrutural.
        lens = one(f"SELECT min(length({qc})), max(length({qc})) FROM t")
        item = {
            "campo": c, "classe": classe(c), "pct_nulos": nulos / n,
            "vazios": vazios, "distintos": distintos,
            "formatos": [(f, k) for f, k in fmts], "comprimento_min_max": lens,
        }
        if c in TOP_OK:
            item["top5"] = q(
                f"SELECT {qc}, count(*) FROM t GROUP BY 1 ORDER BY 2 DESC LIMIT 5"
            )
        campos.append(item)
    res["campos"] = campos

    # ---- Chaves e duplicidades ------------------------------------------------
    res["chaves"] = {
        "id_tec_distintos": one('SELECT count(DISTINCT ID_TEC_SOC_CONSTRUIDA) FROM t')[0],
        "id_tec_com_mais_de_1_linha": one(
            "SELECT count(*) FROM (SELECT ID_TEC_SOC_CONSTRUIDA FROM t GROUP BY 1 HAVING count(*)>1)")[0],
        "linhas_duplicadas_exatas": n - one("SELECT count(*) FROM (SELECT DISTINCT * FROM t)")[0],
        "linhas_sem_beneficiario": one("SELECT count(*) FROM t WHERE ID_BENEFICIARIO IS NULL")[0],
        "linhas_escolares": one("SELECT count(*) FROM t WHERE ST_TECNOLOGIA_ESCOLAR <> 'N'")[0],
        "cruzamento_escolar_x_beneficiario": q(
            "SELECT ST_TECNOLOGIA_ESCOLAR, ID_BENEFICIARIO IS NULL, ID_ESCOLA_BENEFICIARIA IS NULL, count(*) "
            "FROM t GROUP BY ALL ORDER BY 4 DESC"),
        "uf_x_prefixo_ibge_inconsistente": one(
            "SELECT count(*) FROM t WHERE SG_UF <> CASE substr(CO_IBGE,1,2) "
            "WHEN '11' THEN 'RO' WHEN '12' THEN 'AC' WHEN '13' THEN 'AM' WHEN '14' THEN 'RR' "
            "WHEN '15' THEN 'PA' WHEN '16' THEN 'AP' WHEN '17' THEN 'TO' WHEN '21' THEN 'MA' "
            "WHEN '22' THEN 'PI' WHEN '23' THEN 'CE' WHEN '24' THEN 'RN' WHEN '25' THEN 'PB' "
            "WHEN '26' THEN 'PE' WHEN '27' THEN 'AL' WHEN '28' THEN 'SE' WHEN '29' THEN 'BA' "
            "WHEN '31' THEN 'MG' WHEN '32' THEN 'ES' WHEN '33' THEN 'RJ' WHEN '35' THEN 'SP' "
            "WHEN '41' THEN 'PR' WHEN '42' THEN 'SC' WHEN '43' THEN 'RS' WHEN '50' THEN 'MS' "
            "WHEN '51' THEN 'MT' WHEN '52' THEN 'GO' WHEN '53' THEN 'DF' END")[0],
        "ibge_com_mais_de_1_nome_municipio": one(
            "SELECT count(*) FROM (SELECT CO_IBGE FROM t GROUP BY 1 HAVING count(DISTINCT NO_MUNICIPIO)>1)")[0],
    }

    # ---- Identificadores pessoais: só validade agregada -----------------------
    res["pessoais"] = {
        "cpf_preenchidos": one("SELECT count(NU_CPF) FROM t")[0],
        "cpf_formato_11_digitos": one("SELECT count(*) FROM t WHERE regexp_full_match(NU_CPF,'[0-9]{11}')")[0],
        "cpf_dv_invalido": one("SELECT count(*) FROM t WHERE NU_CPF IS NOT NULL AND NOT cpf_ok(NU_CPF)")[0],
        "cpf_distintos": one("SELECT count(DISTINCT NU_CPF) FROM t")[0],
        "cpf_em_mais_de_1_linha": one(
            "SELECT count(*) FROM (SELECT NU_CPF FROM t WHERE NU_CPF IS NOT NULL GROUP BY 1 HAVING count(*)>1)")[0],
        "linhas_com_cpf_repetido": one(
            "SELECT coalesce(sum(k),0) FROM (SELECT count(*) k FROM t WHERE NU_CPF IS NOT NULL GROUP BY NU_CPF HAVING count(*)>1)")[0],
        "nis_preenchidos": one("SELECT count(NU_NIS_BENEFICIARIO) FROM t")[0],
        "nis_dv_invalido": one(
            "SELECT count(*) FROM t WHERE NU_NIS_BENEFICIARIO IS NOT NULL AND NOT nis_ok(NU_NIS_BENEFICIARIO)")[0],
        "nome_com_espaco_nas_pontas": one(
            "SELECT count(*) FROM t WHERE NO_BENEFICIARIO <> trim(NO_BENEFICIARIO)")[0],
        "nome_com_digito": one(
            "SELECT count(*) FROM t WHERE regexp_matches(NO_BENEFICIARIO, '[0-9]')")[0],
        "nome_sem_sobrenome": one(
            "SELECT count(*) FROM t WHERE trim(NO_BENEFICIARIO) NOT LIKE '% %'")[0],
        "co_inep_igual_zero": one("SELECT count(*) FROM t WHERE CO_INEP = '0'")[0],
        "tp_sexo_dist": q("SELECT TP_SEXO, count(*) FROM t GROUP BY 1 ORDER BY 2 DESC"),
        "qt_pessoa_stats": one(
            "SELECT min(TRY_CAST(QT_PESSOA_FAMILIA AS INT)), median(TRY_CAST(QT_PESSOA_FAMILIA AS INT)), "
            "quantile_cont(TRY_CAST(QT_PESSOA_FAMILIA AS INT),0.99), max(TRY_CAST(QT_PESSOA_FAMILIA AS INT)), "
            "count(*) FILTER (WHERE TRY_CAST(QT_PESSOA_FAMILIA AS INT)=0), "
            "count(*) FILTER (WHERE TRY_CAST(QT_PESSOA_FAMILIA AS INT)>20) FROM t"),
    }

    # ---- Coordenadas ----------------------------------------------------------
    con.execute(r"""
        CREATE TABLE g AS SELECT CO_IBGE, SG_UF, GE_LATITUDE AS rlat, GE_LONGITUDE AS rlon,
          TRY_CAST(replace(ltrim(trim(GE_LATITUDE), ''''), ',', '.') AS DOUBLE) AS lat,
          TRY_CAST(replace(ltrim(trim(GE_LONGITUDE), ''''), ',', '.') AS DOUBLE) AS lon,
          length(regexp_extract(GE_LATITUDE, '[.,]([0-9]+)', 1)) AS dlat,
          length(regexp_extract(GE_LONGITUDE, '[.,]([0-9]+)', 1)) AS dlon
        FROM t""")
    geo = {}
    geo["formatos_lat"] = q(
        f"SELECT {FORMATO.format(c='rlat')}, count(*) FROM g WHERE rlat IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 12")
    geo["formatos_lon"] = q(
        f"SELECT {FORMATO.format(c='rlon')}, count(*) FROM g WHERE rlon IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 12")
    geo["com_apostrofo_inicial"] = one("SELECT count(*) FROM g WHERE rlat LIKE '''%' OR rlon LIKE '''%'")[0]
    geo["com_virgula_decimal"] = one("SELECT count(*) FROM g WHERE rlat LIKE '%,%' OR rlon LIKE '%,%'")[0]
    geo["com_ponto_decimal"] = one("SELECT count(*) FROM g WHERE rlat LIKE '%.%' OR rlon LIKE '%.%'")[0]
    geo["nulas"] = one("SELECT count(*) FROM g WHERE rlat IS NULL OR rlon IS NULL")[0]
    geo["so_uma_nula"] = one("SELECT count(*) FROM g WHERE (rlat IS NULL) <> (rlon IS NULL)")[0]
    geo["nao_numericas"] = one(
        "SELECT count(*) FROM g WHERE (rlat IS NOT NULL AND lat IS NULL) OR (rlon IS NOT NULL AND lon IS NULL)")[0]
    geo["zeradas"] = one("SELECT count(*) FROM g WHERE lat = 0 OR lon = 0")[0]
    geo["validas_numericas"] = one("SELECT count(*) FROM g WHERE lat IS NOT NULL AND lon IS NOT NULL")[0]
    dentro = "lat BETWEEN -34 AND 5.3 AND lon BETWEEN -74 AND -34"
    inv = "lon BETWEEN -34 AND 5.3 AND lat BETWEEN -74 AND -34"
    geo["fora_brasil_bbox"] = one(
        f"SELECT count(*) FROM g WHERE lat IS NOT NULL AND lon IS NOT NULL AND lat<>0 AND lon<>0 AND NOT ({dentro})")[0]
    geo["fora_bbox_por_motivo"] = q(f"""
        SELECT CASE
          WHEN {inv} THEN 'invertida (lat<->lon)'
          WHEN lat < -34 AND lat >= -74 AND lon BETWEEN -74 AND -34 THEN 'latitude com valor de longitude'
          WHEN lat BETWEEN -34 AND 5.3 AND lon BETWEEN -34 AND 5.3 THEN 'longitude com valor de latitude'
          WHEN lat < -74 OR lon < -180 THEN 'magnitude impossivel (escala/virgula)'
          WHEN lon < -74 THEN 'longitude a oeste de -74'
          WHEN lat > 5.3 THEN 'latitude ao norte de 5.3'
          ELSE 'outros' END AS motivo, count(*), count(*) FILTER (WHERE lat = lon)
        FROM g WHERE lat IS NOT NULL AND lon IS NOT NULL AND NOT ({dentro})
        GROUP BY 1 ORDER BY 2 DESC""")
    geo["lat_igual_lon"] = one("SELECT count(*) FROM g WHERE lat = lon")[0]
    geo["provavel_invertida"] = one(f"SELECT count(*) FROM g WHERE NOT ({dentro}) AND {inv}")[0]
    geo["sinal_positivo"] = one("SELECT count(*) FROM g WHERE lat > 0 OR lon > 0")[0]
    geo["poucas_casas_lt4"] = one(
        "SELECT count(*) FROM g WHERE lat IS NOT NULL AND lon IS NOT NULL AND (coalesce(dlat,0)<4 OR coalesce(dlon,0)<4)")[0]
    geo["dist_casas_lat"] = q("SELECT coalesce(dlat,0), count(*) FROM g WHERE lat IS NOT NULL GROUP BY 1 ORDER BY 1")
    geo["dist_casas_lon"] = q("SELECT coalesce(dlon,0), count(*) FROM g WHERE lon IS NOT NULL GROUP BY 1 ORDER BY 1")
    geo["percentis"] = {
        eixo: one(
            f"SELECT min({eixo}), quantile_cont({eixo},0.01), quantile_cont({eixo},0.25), median({eixo}), "
            f"quantile_cont({eixo},0.75), quantile_cont({eixo},0.99), max({eixo}) FROM g "
            f"WHERE {dentro}")
        for eixo in ("lat", "lon")
    }
    geo["linhas_em_pontos_duplicados"] = one(
        f"SELECT coalesce(sum(k),0) FROM (SELECT count(*) k FROM g WHERE {dentro} GROUP BY lat, lon HAVING count(*)>1)")[0]
    geo["pontos_distintos_repetidos"] = one(
        f"SELECT count(*) FROM (SELECT 1 FROM g WHERE {dentro} GROUP BY lat, lon HAVING count(*)>1)")[0]
    geo["max_linhas_mesmo_ponto"] = one(
        f"SELECT max(k) FROM (SELECT count(*) k FROM g WHERE {dentro} GROUP BY lat, lon)")[0]
    # Heurística sem malha: distância ao ponto mediano das tecnologias do mesmo município.
    con.execute(f"""
        CREATE TABLE gm AS
        WITH v AS (SELECT * FROM g WHERE {dentro}),
             c AS (SELECT CO_IBGE, median(lat) mlat, median(lon) mlon, count(*) k FROM v GROUP BY 1)
        SELECT v.SG_UF, c.k,
               111.2 * sqrt(power(v.lat-c.mlat,2) + power((v.lon-c.mlon)*cos(radians(c.mlat)),2)) AS km
        FROM v JOIN c USING (CO_IBGE)""")
    geo["dist_mediana_municipio_km"] = one(
        "SELECT median(km), quantile_cont(km,0.95), quantile_cont(km,0.99), "
        "count(*) FILTER (WHERE km>50), count(*) FILTER (WHERE km>100), count(*) FILTER (WHERE km>300), count(*) FROM gm")
    geo["dist_mun_gt50_por_uf"] = q(
        "SELECT SG_UF, count(*) FILTER (WHERE km>50), count(*) FROM gm GROUP BY 1 ORDER BY 2 DESC")
    geo["pct_nulas_por_uf"] = q(
        "SELECT SG_UF, count(*) FILTER (WHERE GE_LATITUDE IS NULL OR GE_LONGITUDE IS NULL), count(*) FROM t GROUP BY 1 ORDER BY 2 DESC")
    res["coordenadas"] = geo

    # ---- Datas ----------------------------------------------------------------
    datas = {}
    for c in DATAS:
        e = f'TRY_CAST("{c}" AS TIMESTAMP)'
        d = {}
        d["formatos"] = q(f"SELECT {FORMATO.format(c=chr(34)+c+chr(34))}, count(*) FROM t GROUP BY 1 ORDER BY 2 DESC LIMIT 3")
        d["nulos"], d["invalidas"], d["min"], d["max"], d["futuro"], d["antes_2003"], d["hora_nao_zero"] = one(
            f"SELECT count(*) FILTER (WHERE \"{c}\" IS NULL), "
            f"count(*) FILTER (WHERE \"{c}\" IS NOT NULL AND {e} IS NULL), "
            f"strftime(min({e}),'%Y-%m-%d'), strftime(max({e}),'%Y-%m-%d'), "
            f"count(*) FILTER (WHERE {e} > DATE '{DATA_REF}'), "
            f"count(*) FILTER (WHERE {e} < DATE '2003-01-01'), "
            f"count(*) FILTER (WHERE {e}::TIME <> TIME '00:00:00') FROM t")
        d["por_ano"] = q(f"SELECT year({e}) a, count(*) FROM t WHERE {e} IS NOT NULL GROUP BY 1 ORDER BY 1")
        datas[c] = d
    datas["fim_antes_do_inicio"] = one(
        "SELECT count(*) FROM t WHERE TRY_CAST(DT_FIM_CONSTR AS TIMESTAMP) < TRY_CAST(DT_INICIO_CONSTR AS TIMESTAMP)")[0]
    datas["duracao_obra_dias"] = one(
        "SELECT median(d), quantile_cont(d,0.95), max(d), count(*) FILTER (WHERE d>365) FROM "
        "(SELECT date_diff('day', TRY_CAST(DT_INICIO_CONSTR AS TIMESTAMP), TRY_CAST(DT_FIM_CONSTR AS TIMESTAMP)) d FROM t)")
    datas["ano_fim_vs_ano_contrato"] = one(
        "SELECT count(*) FILTER (WHERE year(TRY_CAST(DT_FIM_CONSTR AS TIMESTAMP)) < TRY_CAST(ANO_CONTRATO AS INT)) FROM t")[0]
    datas["registro_igual_criacao"] = one(
        "SELECT count(*) FILTER (WHERE DT_REGISTRO = DT_CRIACAO), count(*) FILTER (WHERE DT_REGISTRO IS NOT NULL) FROM t")
    res["datas"] = datas

    # ---- Contagens ------------------------------------------------------------
    res["por_uf"] = q("SELECT SG_UF, count(*), count(DISTINCT CO_IBGE) FROM t GROUP BY 1 ORDER BY 2 DESC")
    res["por_tecnologia"] = q(
        "SELECT SG_TECNOLOGIA, NU_MODELO_TECNOLOGIA, NO_TIPO_USO, NO_TIPO_FINALIDADE, count(*) "
        "FROM t GROUP BY ALL ORDER BY 5 DESC")

    out = SAIDA_DIR / "perfil_csv.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"OK: {n} linhas perfiladas -> {out}")


def _cpf_ok(s: str | None) -> bool:
    if s is None or len(s) != 11 or not s.isdigit() or s == s[0] * 11:
        return False
    d = [int(x) for x in s]
    for i in (9, 10):
        tot = sum(d[j] * (i + 1 - j) for j in range(i))
        dv = (tot * 10) % 11 % 10
        if dv != d[i]:
            return False
    return True


def _nis_ok(s: str | None) -> bool:
    if s is None or len(s) != 11 or not s.isdigit() or s == s[0] * 11:
        return False
    pesos = [3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    tot = sum(int(s[i]) * pesos[i] for i in range(10))
    r = 11 - tot % 11
    dv = 0 if r in (10, 11) else r
    return dv == int(s[10])


if __name__ == "__main__":
    main()
