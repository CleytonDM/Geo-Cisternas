r"""
verificar_commit.py: barreira contra publicação de dados pessoais ou de dados brutos.

Usado pelo hook .githooks/pre-commit (ativado com: git config core.hooksPath .githooks).
Também pode ser rodado à mão:
    python pipeline\verificar_commit.py            # arquivos preparados (git diff --cached)
    python pipeline\verificar_commit.py --todos    # todos os arquivos versionados + preparados
    python pipeline\verificar_commit.py arq1 arq2  # arquivos específicos

Bloqueia (exit 1):
  1. arquivos em pastas de dados (dados/, site/tiles/, site/data/, .venv/) ou com extensão de dados
     (.csv, .tsv, .xls(x), .parquet, .pmtiles, .mbtiles, .fgb, .gpkg, .shp/.dbf/.shx/.prj,
      .geojson, .geojsonl, .sqlite, .db, .zip, .7z, .gz);
  2. arquivos maiores que 50 MB;
  3. qualquer sequência de 11 dígitos (ou 999.999.999-99) que seja um CPF com dígito verificador válido;
  4. arquivos tabulares/JSON que tragam nomes de colunas pessoais (NU_CPF, NO_BENEFICIARIO, ...).
Só usa a biblioteca padrão do Python.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PASTAS_PROIBIDAS = ("dados/", "site/tiles/", "site/data/", ".venv/", "docs/capturas/")
EXT_DADOS = {".csv", ".tsv", ".xls", ".xlsx", ".parquet", ".pmtiles", ".mbtiles", ".fgb", ".gpkg", ".shp",
             ".dbf", ".shx", ".prj", ".cpg", ".geojson", ".geojsonl", ".sqlite", ".db", ".zip", ".7z", ".gz"}
EXT_TABULAR = {".json", ".jsonl", ".ndjson", ".txt"}
COLUNAS_PESSOAIS = ("NU_CPF", "NO_BENEFICIARIO", "NU_NIS_BENEFICIARIO", "CO_FAMILIAR_FAM", "ID_BENEFICIARIO", "TP_SEXO")
LIMITE = 50 * 1024 * 1024
RE_CPF = re.compile(rb"(?<!\d)(\d{11}|\d{3}\.\d{3}\.\d{3}-\d{2})(?!\d)")


def cpf_valido(s: str) -> bool:
    s = re.sub(r"\D", "", s)
    if len(s) != 11 or s == s[0] * 11:
        return False
    d = [int(x) for x in s]
    return all((sum(d[j] * (i + 1 - j) for j in range(i)) * 10) % 11 % 10 == d[i] for i in (9, 10))


def git(*args: str) -> list[str]:
    r = subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8")
    return [l for l in r.stdout.splitlines() if l.strip()]


def verificar(arquivos: list[str]) -> list[str]:
    falhas = []
    for rel in arquivos:
        relp = rel.replace("\\", "/")
        p = RAIZ / relp
        if any(relp.startswith(d) for d in PASTAS_PROIBIDAS) and not relp.endswith("/README.md"):
            falhas.append(f"{relp}: pasta de dados/privada não pode ser versionada")
            continue
        if p.suffix.lower() in EXT_DADOS:
            falhas.append(f"{relp}: extensão de arquivo de dados ({p.suffix})")
            continue
        if not p.is_file():
            continue  # arquivo removido no commit
        if p.stat().st_size > LIMITE:
            falhas.append(f"{relp}: maior que 50 MB")
            continue
        conteudo = p.read_bytes()
        n = sum(cpf_valido(m.decode()) for m in RE_CPF.findall(conteudo))
        if n:
            falhas.append(f"{relp}: {n} valor(es) com formato de CPF válido")
        if p.suffix.lower() in EXT_TABULAR:
            texto = conteudo.decode("utf-8", errors="ignore")
            cols = [c for c in COLUNAS_PESSOAIS if c in texto]
            if cols:
                falhas.append(f"{relp}: arquivo de dados com colunas pessoais {cols}")
    return falhas


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if args:
        arquivos = args
    elif "--todos" in sys.argv:
        arquivos = sorted(set(git("ls-files")) | set(git("diff", "--cached", "--name-only", "--diff-filter=ACMR")))
    else:
        arquivos = git("diff", "--cached", "--name-only", "--diff-filter=ACMR")
    falhas = verificar(arquivos)
    if falhas:
        print("BLOQUEADO pela verificação de dados pessoais/dados brutos:")
        for f in falhas:
            print("  -", f)
        sys.exit(1)
    print(f"verificar_commit: OK ({len(arquivos)} arquivo(s) verificados)")


if __name__ == "__main__":
    main()
