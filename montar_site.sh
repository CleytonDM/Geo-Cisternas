#!/usr/bin/env bash
# Monta a versão publicável do site em _site/ (usado pelo Cloudflare Pages e pelo deploy manual).
# Os dados grandes (tiles/, data/) e o servidor local (servir.py) não entram: os dados vêm do R2.
set -euo pipefail
cd "$(dirname "$0")"
rm -rf _site
mkdir -p _site
cp -R site/. _site/
rm -rf _site/servir.py _site/tiles _site/data
echo "Site montado em _site/ ($(find _site -type f | wc -l) arquivos)"
