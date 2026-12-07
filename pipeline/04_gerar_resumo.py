"""
04_gerar_resumo.py — Gera os dados pequenos que o site usa para menus e totalizador.

Entrada: parquet público ([saida].parquet do config.toml). Nunca lê a base bruta.
Saídas (em site/data/):
  resumo.json   listas para os menus: UFs, municípios (código IBGE, bbox, comunidades),
                modelos, parcerias (instrumentos), contratos; e a descrição do cubo.
  cubo.bin.gz   contagens agregadas por município × modelo × parceria × contrato ×
                dia da data de referência × comunidade × "aparece no mapa".
                Binário colunar (little-endian), compactado com gzip.

Data de referência (filtro de tempo): DT_FIM_CONSTR; se nula, DT_INICIO_CONSTR.
Nada pessoal: só contagens e nomes de lugares/entidades. Verificado no fim (exit 1).

Parcerias e contratos: rótulos "Ano - UF - nº - parceira" e "executora - nº/ano", com nome
resumido e UF da sede vindos das tabelas do SIG Cisternas ([referencias.sig] do config.toml).
Das tabelas do SIG só se leem colunas institucionais (CNPJ, nome, sigla, município da sede).

Uso:
    .venv\\Scripts\\python pipeline\\04_gerar_resumo.py [--config pipeline\\config.toml]
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import tomllib
import unicodedata
from datetime import date
from pathlib import Path

import duckdb
import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
SAIDA = RAIZ / "site" / "data"
DIA0 = date(2000, 1, 1)
LAT_MERC = 85.0511
UF_NOME = {
    "11": ("RO", "Rondônia"), "12": ("AC", "Acre"), "13": ("AM", "Amazonas"), "14": ("RR", "Roraima"),
    "15": ("PA", "Pará"), "16": ("AP", "Amapá"), "17": ("TO", "Tocantins"), "21": ("MA", "Maranhão"),
    "22": ("PI", "Piauí"), "23": ("CE", "Ceará"), "24": ("RN", "Rio Grande do Norte"),
    "25": ("PB", "Paraíba"), "26": ("PE", "Pernambuco"), "27": ("AL", "Alagoas"), "28": ("SE", "Sergipe"),
    "29": ("BA", "Bahia"), "31": ("MG", "Minas Gerais"), "32": ("ES", "Espírito Santo"),
    "33": ("RJ", "Rio de Janeiro"), "35": ("SP", "São Paulo"), "41": ("PR", "Paraná"),
    "42": ("SC", "Santa Catarina"), "43": ("RS", "Rio Grande do Sul"), "50": ("MS", "Mato Grosso do Sul"),
    "51": ("MT", "Mato Grosso"), "52": ("GO", "Goiás"), "53": ("DF", "Distrito Federal"),
}
# Pontos usados para calcular o retângulo (bbox) de município/UF.
BONS = "('ok', 'poucas_casas_decimais', 'ponto_duplicado', 'na_divisa_municipal')"


def caminho(p: str | Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else RAIZ / p


def normalizar(s: str) -> str:
    """Igual a 05_gerar_areas_comunidades.normalizar."""
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s).strip().upper()


def normalizar_js(s: str) -> str:
    """Reproduz a normalização do site (app.js: chaveComunidade)."""
    s = re.sub("[\u0300-\u036f]", "", unicodedata.normalize("NFD", s))
    return re.sub(r"\s+", " ", s).strip().upper()


def item_comunidade(nome: str, chave: str, variantes: list[str]):
    if variantes == [nome] and normalizar_js(nome) == chave:
        return nome
    return [nome, variantes] if normalizar_js(nome) == chave else [nome, variantes, chave]


def nome_resumido(sigla: str, nome: str | None) -> str:
    """Nome curto para os rótulos. Município: nome sem "Município de" e sem "- UF" (a sigla do SIG
    é truncada em 20 caracteres). Demais: sigla sem o prefixo "UF - " e sem o sufixo " - UF".
    Hífen com espaços dentro do nome vira hífen simples, para o " - " separar só os campos."""
    nome = re.sub(r"\s+", " ", (nome or "").strip())
    if nome.startswith("Município de"):
        s = re.sub(r"\s*-\s*[A-Z]{2}$", "", re.sub(r"^(Município de\s+)+", "", nome))
    else:
        s = re.sub(r"\s+", " ", (sigla or "").strip())
        s = re.sub(r"^[A-Z]{2} - ", "", s)
        s = re.sub(r"\s*-\s*([A-Z]{2})?$", "", s)
    return re.sub(r"\s+-\s+", "-", s).strip() or (sigla or "").strip()


def carregar_entidades(con, cfg: dict) -> dict[str, tuple[str, str | None, str]]:
    """CNPJ -> (nome resumido, nome completo, UF da sede), das tabelas do SIG.
    Lê SÓ colunas institucionais: a tabela de executoras também tem dados do representante legal."""
    ref = cfg.get("referencias", {}).get("sig", {})
    arqs = {k: caminho(ref[k]) for k in ("entidade_parceira", "entidade_executora", "municipio") if k in ref}
    if len(arqs) < 3 or not all(p.exists() for p in arqs.values()):
        print("AVISO: tabelas do SIG ausentes; rótulos com a sigla da base e UF '??'.")
        return {}
    rd = lambda p, cols: f"SELECT {cols} FROM read_csv('{p.as_posix()}', header=true, all_varchar=true, quote='\"', escape='\"')"  # noqa: E731
    con.execute("CREATE TEMP TABLE sig_mun AS " + rd(arqs["municipio"], "PK_MUNICIPIO, NU_COD_COMPLETO_MUNICIPIO AS ibge"))
    ent = {}
    for chave in ("entidade_executora", "entidade_parceira"):  # parceira prevalece se o CNPJ estiver nas duas
        for cnpj, sg, nome, ibge in con.execute(f"""
                SELECT e.NU_CNPJ, e.SG_ENTIDADE, e.NO_ENTIDADE, m.ibge
                FROM ({rd(arqs[chave], "NU_CNPJ, SG_ENTIDADE, NO_ENTIDADE, FK_MUNICIPIO")}) e
                LEFT JOIN sig_mun m ON m.PK_MUNICIPIO = e.FK_MUNICIPIO""").fetchall():
            uf = UF_NOME.get((ibge or "")[:2], ("??", ""))[0]
            ent[cnpj] = (nome_resumido(sg, nome), re.sub(r"\s+", " ", nome or "").strip() or None, uf)
    return ent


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
    col = cfg["colunas"]
    lat, lon = col.get("latitude_saida", col["latitude"]), col.get("longitude_saida", col["longitude"])
    pq = caminho(cfg["saida"]["parquet"]).as_posix()
    TOL = float(cfg["qualidade"].get("tolerancia_divisa_m", 1000))

    con = duckdb.connect()
    con.execute(f"""
        CREATE TABLE p AS SELECT
          CO_IBGE AS cod, SG_UF AS uf, NO_MUNICIPIO AS mun,
          NU_MODELO_TECNOLOGIA AS modelo, SG_TECNOLOGIA AS tecnologia,
          NO_TIPO_USO AS uso, NO_TIPO_FINALIDADE AS finalidade,
          SG_ENTIDADE_PARCEIRA AS parceira, CNPJ_PARCEIRA AS cnpj_par,
          NU_INSTRUMENTO AS nu_inst, ANO_INSTRUMENTO::VARCHAR AS ano_inst,
          NU_CONTRATO || '/' || ANO_CONTRATO::VARCHAR AS contrato, SG_ENTIDADE_EXECUTORA AS executora,
          CNPJ_EXECUTORA AS cnpj_exe, NU_CONTRATO AS nu_ct, ANO_CONTRATO AS ano_ct,
          NO_COMUNIDADE AS comunidade,
          date_diff('day', DATE '{DIA0}', coalesce(DT_FIM_CONSTR, DT_INICIO_CONSTR)::DATE) AS dia,
          -- mapa: 0 = sem coordenada utilizável (não está nos tiles); 1 = no mapa; 2 = no mapa, mas fora do
          -- município informado além da tolerância (inclui fora do Brasil/mar): oculto pelo seletor do site.
          CASE WHEN NOT ("{lat}" IS NOT NULL AND "{lon}" IS NOT NULL AND abs("{lat}") <= {LAT_MERC} AND abs("{lon}") <= 180) THEN 0
               WHEN CO_IBGE_PONTO = CO_IBGE OR coalesce(DIST_LIMITE_MUN_M, 1e12) <= {TOL} THEN 1
               ELSE 2 END AS mapa,
          "{lat}" AS lat, "{lon}" AS lon, QUALIDADE_COORD AS qual
        FROM read_parquet('{pq}')""")
    q = lambda s: con.execute(s).fetchall()  # noqa: E731

    # ---- Dimensões ---------------------------------------------------------
    municipios = q(f"""
        SELECT cod, any_value(mun), any_value(uf), count(*),
          quantile_cont(lon, 0.02) FILTER (WHERE qual IN {BONS}), quantile_cont(lat, 0.02) FILTER (WHERE qual IN {BONS}),
          quantile_cont(lon, 0.98) FILTER (WHERE qual IN {BONS}), quantile_cont(lat, 0.98) FILTER (WHERE qual IN {BONS})
        FROM p GROUP BY cod ORDER BY any_value(uf), any_value(mun)""")
    mun_idx = {m[0]: i for i, m in enumerate(municipios)}
    # Comunidades agrupadas pelo nome NORMALIZADO (maiúsculas, sem acento, espaços aparados),
    # o mesmo critério das áreas (05). Nome de exibição = grafia mais frequente.
    grafias: dict[str, dict[str, list]] = {}
    for cod, nome, k in q("SELECT cod, comunidade, count(*) FROM p WHERE comunidade IS NOT NULL GROUP BY 1, 2"):
        grafias.setdefault(cod, {}).setdefault(normalizar(nome), []).append((nome, k))
    comunidades, com_idx = {}, {}
    for cod, grupos in grafias.items():
        lista = []
        for chave, vs in grupos.items():
            vs.sort(key=lambda t: (-t[1], t[0]))
            lista.append((vs[0][0], chave, [v for v, _ in vs]))
        lista.sort(key=lambda t: normalizar(t[0]))
        comunidades[cod] = lista
        com_idx[cod] = {v: i + 1 for i, (_, _, vs) in enumerate(lista) for v in vs}
    if max((len(v) for v in comunidades.values()), default=0) >= 65535:
        sys.exit("ERRO: município com comunidades demais para índice u16")

    ufs = q(f"""
        SELECT substr(cod, 1, 2), any_value(uf), count(*), count(DISTINCT cod),
          quantile_cont(lon, 0.005) FILTER (WHERE qual IN {BONS}), quantile_cont(lat, 0.005) FILTER (WHERE qual IN {BONS}),
          quantile_cont(lon, 0.995) FILTER (WHERE qual IN {BONS}), quantile_cont(lat, 0.995) FILTER (WHERE qual IN {BONS})
        FROM p GROUP BY 1 ORDER BY 2""")
    modelos = q("""SELECT modelo, any_value(tecnologia), any_value(uso), any_value(finalidade), count(*)
                   FROM p GROUP BY 1 ORDER BY 5 DESC""")
    mod_idx = {m[0]: i for i, m in enumerate(modelos)}
    # Parceria = instrumento (nº + ano), sempre de uma única parceira. Contrato = nº/ano + executora;
    # nos tiles ele é identificado por CONTRATO + SG_ENTIDADE_EXECUTORA + SG_ENTIDADE_PARCEIRA.
    ent = carregar_entidades(con, cfg)
    info = lambda cnpj, sigla: ent.get(cnpj) or (nome_resumido(sigla, None), None, "??")  # noqa: E731
    if q("""SELECT count(*) FROM (SELECT ano_inst, nu_inst FROM p GROUP BY 1, 2 HAVING count(DISTINCT cnpj_par) > 1)""")[0][0] \
            or q("""SELECT count(*) FROM (SELECT contrato, executora, parceira FROM p GROUP BY 1, 2, 3
                    HAVING count(DISTINCT (ano_inst, nu_inst)) > 1 OR count(DISTINCT cnpj_exe) > 1)""")[0][0]:
        sys.exit("ERRO: instrumento com mais de uma parceira, ou contrato ambíguo entre instrumentos/executoras")
    parcerias = []
    for ano, nu, sg, cnpj, k in q("""SELECT ano_inst, nu_inst, any_value(parceira), any_value(cnpj_par), count(*)
                                     FROM p GROUP BY 1, 2"""):
        curto, nome, uf = info(cnpj, sg)
        parcerias.append({"rotulo": f"{ano} - {uf} - {nu} - {curto}", "parceira": sg, "nome": nome,
                          "ano": int(ano), "uf": uf, "numero": nu, "n": k})
    parcerias.sort(key=lambda r: (-r["ano"], r["uf"], int(r["numero"]) if r["numero"].isdigit() else 0, r["numero"]))
    pc_idx = {(str(r["ano"]), r["numero"]): i for i, r in enumerate(parcerias)}
    contratos = []
    for ct, ex, sg, cnpj, ano, nu, nu_ct, ano_ct, k, d0, d1 in q("""
            SELECT contrato, executora, parceira, any_value(cnpj_exe), any_value(ano_inst), any_value(nu_inst),
                   any_value(nu_ct), any_value(ano_ct), count(*), min(dia), max(dia)
            FROM p GROUP BY 1, 2, 3"""):
        curto, nome, _ = info(cnpj, ex)
        contratos.append({"rotulo": f"{curto} - {ct}", "contrato": ct, "executora": ex, "parceira": sg, "nome": nome,
                          "parceria": pc_idx[(ano, nu)], "n": k, "dia_min": d0, "dia_max": d1,
                          "_ordem": (pc_idx[(ano, nu)], -int(ano_ct), int(nu_ct) if nu_ct.isdigit() else 0, curto)})
    contratos.sort(key=lambda c: c.pop("_ordem"))
    for i, c in enumerate(contratos):
        parcerias[c["parceria"]].setdefault("contratos", []).append(i)
    con_idx = {(c["contrato"], c["executora"], c["parceira"]): i for i, c in enumerate(contratos)}
    if len(set(r["rotulo"] for r in parcerias)) != len(parcerias):
        sys.exit("ERRO: rótulos de parceria repetidos")
    if len(modelos) > 255 or len(parcerias) > 65535 or len(contratos) > 65535:
        sys.exit("ERRO: dimensão grande demais para o índice do cubo")

    bb = lambda r: [round(v, 4) for v in r] if all(v is not None for v in r) else None  # noqa: E731

    # ---- Cubo ---------------------------------------------------------------
    linhas = q("""SELECT cod, modelo, parceira, contrato, executora, dia, comunidade, mapa, count(*)
                  FROM p GROUP BY ALL""")  # parceira entra só para achar o contrato (e dele a parceria)
    n = len(linhas)
    a_mun = np.empty(n, "<u2"); a_con = np.empty(n, "<u2"); a_dia = np.empty(n, "<u2")
    a_com = np.empty(n, "<u2"); a_n = np.empty(n, "<u2")
    a_par = np.empty(n, "<u2"); a_mod = np.empty(n, "u1"); a_map = np.empty(n, "u1")
    for i, (cod, mo, pa_, ct, ex, dia, cm, mp, k) in enumerate(linhas):
        if k > 65535:
            sys.exit("ERRO: contagem > 65535 numa célula do cubo")
        ci = con_idx[(ct, ex, pa_)]
        a_mun[i] = mun_idx[cod]; a_mod[i] = mod_idx[mo]; a_par[i] = contratos[ci]["parceria"]
        a_con[i] = ci; a_dia[i] = dia; a_n[i] = k; a_map[i] = mp
        a_com[i] = com_idx[cod][cm] if cm is not None else 0
    ordem = np.lexsort((a_dia, a_mun))  # ordena por município, depois dia
    colunas = [("mun", a_mun), ("contrato", a_con), ("dia", a_dia), ("com", a_com), ("n", a_n),
               ("parceria", a_par), ("modelo", a_mod), ("mapa", a_map)]
    binario = b"".join(arr[ordem].tobytes() for _, arr in colunas)

    resumo = {
        "gerado_de": Path(pq).name,
        "data_referencia": "DT_FIM_CONSTR (data de conclusão da construção); se nula, DT_INICIO_CONSTR",
        "dia0": DIA0.isoformat(),
        "total": int(a_n.sum()),
        "total_no_mapa": int(a_n[a_map >= 1].sum()),
        "total_ocultavel_fora_municipio": int(a_n[a_map == 2].sum()),
        "tolerancia_divisa_m": TOL,
        "cubo": {"arquivo": "cubo.bin.gz", "linhas": n,
                 "colunas": [[nome, arr.dtype.str.lstrip("<|")] for nome, arr in colunas]},
        "ufs": [{"cod": c, "sigla": s, "nome": UF_NOME.get(c, (s, s))[1], "n": k, "municipios": nm,
                 "bbox": bb(r)} for c, s, k, nm, *r in ufs],
        "municipios": [{"cod": c, "nome": nm, "uf": uf, "n": k, "bbox": bb(r),
                        # cada item: "nome" | [nome, [variantes]] | [nome, [variantes], chave].
                        # A chave só é gravada quando difere da normalização feita no navegador.
                        "comunidades": [item_comunidade(n, k_, vs) for n, k_, vs in comunidades.get(c, [])]}
                       for c, nm, uf, k, *r in municipios],
        "modelos": [{"cod": c, "nome": nm, "uso": u, "finalidade": f, "n": k} for c, nm, u, f, k in modelos],
        # parcerias: do ano mais recente para o mais antigo; "contratos" = índices em contratos.
        # contratos: chave nos tiles = CONTRATO + SG_ENTIDADE_EXECUTORA + SG_ENTIDADE_PARCEIRA.
        "parcerias": parcerias,
        "contratos": contratos,
    }
    texto = json.dumps(resumo, ensure_ascii=False, separators=(",", ":"))

    # ---- Verificação de privacidade -------------------------------------------
    suspeitos = [m for m in re.findall(r"(?<!\d)\d{11}(?!\d)", texto) if cpf_valido(m)]
    proibidos = [c for c in col["pessoais"] if c in texto]
    if suspeitos or proibidos:
        print(f"FALHOU: {len(suspeitos)} valores com formato de CPF válido; colunas pessoais citadas: {proibidos}")
        sys.exit(1)

    SAIDA.mkdir(parents=True, exist_ok=True)
    (SAIDA / "resumo.json").write_text(texto, encoding="utf-8")
    (SAIDA / "cubo.bin.gz").write_bytes(gzip.compress(binario, 9))
    print(json.dumps({
        "linhas_cubo": n, "total": resumo["total"], "total_no_mapa": resumo["total_no_mapa"],
        "total_ocultavel_fora_municipio": resumo["total_ocultavel_fora_municipio"],
        "municipios": len(municipios), "comunidades": sum(len(v) for v in comunidades.values()),
        "modelos": len(modelos), "parcerias": len(parcerias), "contratos": len(contratos),
        "parcerias_uf_desconhecida": sum(r["uf"] == "??" for r in parcerias),
        "bytes_resumo_json": (SAIDA / "resumo.json").stat().st_size,
        "bytes_cubo_bin": len(binario), "bytes_cubo_gz": (SAIDA / "cubo.bin.gz").stat().st_size,
    }, ensure_ascii=False, indent=1))
    print("VERIFICAÇÃO DE PRIVACIDADE: OK")


if __name__ == "__main__":
    main()
