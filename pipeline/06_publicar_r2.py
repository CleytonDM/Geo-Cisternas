r"""
06_publicar_r2.py: envia os dados PÚBLICOS do site para o Cloudflare R2 (API compatível com S3).

O que é enviado (chaves no bucket = caminhos relativos a site/):
    tiles/cisternas.pmtiles
    tiles/pontos_baixo_z0..z8.pmtiles  (pontos de zoom baixo, desbaste por pixel)
    data/resumo.json
    data/cubo.bin.gz
    data/comunidades/*.geojson  (+ _resumo.json)
    data/unidades.json, data/unidades_ids.json, data/unidades_cubo.bin.gz, data/unidades/*.geojson
Nada de dados/ (bruto, processados, referências) é enviado.

Pré-requisitos:
  - .env na raiz do projeto (copie de .env.exemplo) com R2_ACCOUNT_ID, R2_ACCESS_KEY_ID,
    R2_SECRET_ACCESS_KEY, R2_BUCKET e (opcional) R2_PUBLIC_URL;
  - .venv\Scripts\python -m pip install boto3

Uso:
    .venv\Scripts\python pipeline\06_publicar_r2.py --simular     # só lista o que seria enviado
    .venv\Scripts\python pipeline\06_publicar_r2.py               # envia (só arquivos novos/alterados)
    .venv\Scripts\python pipeline\06_publicar_r2.py --cors        # também aplica pipeline/r2/cors.json ao bucket
    .venv\Scripts\python pipeline\06_publicar_r2.py --somente data/unidades   # só as chaves com esse prefixo

Antes de enviar, roda a mesma verificação de dados pessoais dos outros scripts (CPF válido).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SITE = RAIZ / "site"
TIPOS = {
    ".pmtiles": "application/vnd.pmtiles",
    ".json": "application/json; charset=utf-8",
    ".geojson": "application/geo+json; charset=utf-8",
    ".gz": "application/octet-stream",  # o site descompacta sozinho; não usar Content-Encoding
}
CACHE = "public, max-age=3600"


def carregar_env() -> dict:
    env = dict(os.environ)
    arq = RAIZ / ".env"
    if arq.exists():
        for linha in arq.read_text(encoding="utf-8").splitlines():
            linha = linha.strip()
            if linha and not linha.startswith("#") and "=" in linha:
                k, v = linha.split("=", 1)
                env.setdefault(k.strip(), v.strip())
    return env


def arquivos() -> list[Path]:
    lista = [SITE / "tiles" / "cisternas.pmtiles", SITE / "data" / "resumo.json", SITE / "data" / "cubo.bin.gz"]
    lista += sorted((SITE / "tiles").glob("pontos_baixo_z*.pmtiles"))
    lista += sorted((SITE / "data" / "comunidades").glob("*.geojson"))
    lista += [SITE / "data" / "comunidades" / "_resumo.json"]
    # Unidades territoriais especiais (08_gerar_unidades_territoriais.py), se geradas.
    lista += [p for p in (SITE / "data" / n for n in ("unidades.json", "unidades_ids.json", "unidades_cubo.bin.gz")) if p.exists()]
    lista += sorted((SITE / "data" / "unidades").glob("*.geojson"))
    faltando = [str(p.relative_to(RAIZ)) for p in lista if not p.exists()]
    if faltando:
        sys.exit(f"ERRO: arquivos não encontrados (rode o pipeline 03-05): {faltando[:5]}")
    return lista


def cpf_valido(s: str) -> bool:
    s = re.sub(r"\D", "", s)
    if len(s) != 11 or s == s[0] * 11:
        return False
    d = [int(x) for x in s]
    return all((sum(d[j] * (i + 1 - j) for j in range(i)) * 10) % 11 % 10 == d[i] for i in (9, 10))


def verificar_privacidade(lista: list[Path]) -> None:
    for p in lista:
        if p.suffix in (".json", ".geojson"):
            t = p.read_text(encoding="utf-8")
            if any(cpf_valido(m) for m in re.findall(r"(?<!\d)\d{11}(?!\d)", t)):
                sys.exit(f"BLOQUEADO: {p.name} contém valor com formato de CPF válido")
    print("Verificação de privacidade: OK")


def md5(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--simular", action="store_true")
    ap.add_argument("--cors", action="store_true")
    ap.add_argument("--somente", nargs="+", metavar="PREFIXO",
                    help="envia só as chaves que começam com estes prefixos (ex.: data/unidades)")
    args = ap.parse_args()
    lista = arquivos()
    if args.somente:
        lista = [p for p in lista if p.relative_to(SITE).as_posix().startswith(tuple(args.somente))]
    total = sum(p.stat().st_size for p in lista)
    print(f"{len(lista)} arquivos, {total / 1e6:.1f} MB")
    verificar_privacidade(lista)
    if args.simular:
        for p in lista[:4] + lista[-1:]:
            print("  ", p.relative_to(SITE).as_posix(), TIPOS.get(p.suffix))
        print("  ... (simulação: nada enviado)")
        return

    env = carregar_env()
    faltam = [k for k in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET") if not env.get(k)]
    if faltam:
        sys.exit(f"ERRO: faltam variáveis no .env: {faltam} (ver .env.exemplo)")
    import boto3
    from boto3.s3.transfer import TransferConfig

    s3 = boto3.client("s3", endpoint_url=f"https://{env['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                      aws_access_key_id=env["R2_ACCESS_KEY_ID"], aws_secret_access_key=env["R2_SECRET_ACCESS_KEY"],
                      region_name="auto")
    bucket = env["R2_BUCKET"]
    if args.cors:
        regras = json.loads((RAIZ / "pipeline" / "r2" / "cors.json").read_text(encoding="utf-8"))
        try:
            s3.put_bucket_cors(Bucket=bucket, CORSConfiguration={"CORSRules": regras})
            print("CORS aplicado ao bucket.")
        except s3.exceptions.ClientError as e:
            # Tokens "Object Read & Write" não podem alterar configurações do bucket.
            print(f"AVISO: não foi possível aplicar o CORS ({e.response['Error'].get('Code')}). "
                  "Configure no painel: R2 > bucket > Settings > CORS Policy, com o conteúdo de pipeline/r2/cors.json.")

    cfg = TransferConfig(multipart_threshold=64 * 1024 * 1024, multipart_chunksize=64 * 1024 * 1024)
    enviados = pulados = 0
    for p in lista:
        chave = p.relative_to(SITE).as_posix()
        meta_md5 = md5(p)
        try:
            h = s3.head_object(Bucket=bucket, Key=chave)
            if h.get("Metadata", {}).get("md5") == meta_md5:
                pulados += 1
                continue
        except s3.exceptions.ClientError:
            pass
        s3.upload_file(str(p), bucket, chave, Config=cfg, ExtraArgs={
            "ContentType": TIPOS.get(p.suffix, "application/octet-stream"),
            "CacheControl": CACHE, "Metadata": {"md5": meta_md5}})
        enviados += 1
        if enviados % 100 == 0:
            print(f"  {enviados} enviados...")
    print(f"Enviados: {enviados} · já atualizados: {pulados}")
    if env.get("R2_PUBLIC_URL"):
        print(f"Teste: {env['R2_PUBLIC_URL'].rstrip('/')}/data/resumo.json")
        print("No GitHub Pages o site usa DADOS_R2_PUBLICO (site/config.js); no Cloudflare Pages lê /dados pelo binding.")


if __name__ == "__main__":
    main()
