"""
servir.py — Servidor local do site do mapa (Python puro, sem dependências).

Diferente do `python -m http.server`, atende requisições HTTP Range (necessárias para
ler arquivos .pmtiles) e envia os tipos MIME corretos.

Uso (na raiz do projeto):
    python site\\servir.py            -> http://localhost:8000
    python site\\servir.py 8080 --abrir
"""
from __future__ import annotations

import http.server
import os
import re
import sys
import threading
import webbrowser
from pathlib import Path

PASTA = Path(__file__).resolve().parent
MIME_EXTRA = {
    ".pmtiles": "application/octet-stream",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".geojson": "application/geo+json",
    ".svg": "image/svg+xml",
    ".gz": "application/gzip",
    ".bin": "application/octet-stream",
    ".css": "text/css; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".wasm": "application/wasm",
}
RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)$")
BLOCO = 1 << 16


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(PASTA), **kw)

    def guess_type(self, path):
        ext = os.path.splitext(path)[1].lower()
        return MIME_EXTRA.get(ext) or super().guess_type(path)

    def end_headers(self):
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def send_head(self):
        self._restante = None
        rng = self.headers.get("Range")
        caminho = self.translate_path(self.path)
        if not rng or os.path.isdir(caminho):
            return super().send_head()
        try:
            f = open(caminho, "rb")
        except OSError:
            self.send_error(404, "Arquivo não encontrado")
            return None
        tam = os.fstat(f.fileno()).st_size
        m = RANGE_RE.match(rng.strip())
        if not m or (m.group(1) == "" and m.group(2) == ""):
            f.close()
            self.send_error(400, "Range inválido")
            return None
        if m.group(1) == "":  # sufixo: últimos N bytes
            ini, fim = max(0, tam - int(m.group(2))), tam - 1
        else:
            ini = int(m.group(1))
            fim = min(int(m.group(2)), tam - 1) if m.group(2) else tam - 1
        if ini >= tam or ini > fim:
            f.close()
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{tam}")
            self.end_headers()
            return None
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(caminho))
        self.send_header("Content-Range", f"bytes {ini}-{fim}/{tam}")
        self.send_header("Content-Length", str(fim - ini + 1))
        self.end_headers()
        f.seek(ini)
        self._restante = fim - ini + 1
        return f

    def copyfile(self, source, outputfile):
        restante = getattr(self, "_restante", None)
        if restante is None:
            return super().copyfile(source, outputfile)
        while restante > 0:
            buf = source.read(min(BLOCO, restante))
            if not buf:
                break
            outputfile.write(buf)
            restante -= len(buf)
        self._restante = None

    def log_message(self, fmt, *args):
        if "--verbose" in sys.argv:
            super().log_message(fmt, *args)


class Servidor(http.server.ThreadingHTTPServer):
    # Fila maior: o mapa pede dezenas de tiles de uma vez; com a fila padrão (5) o
    # Windows recusa conexões (ERR_CONNECTION_REFUSED) em rajadas.
    request_queue_size = 256
    daemon_threads = True


def main() -> None:
    nums = [a for a in sys.argv[1:] if a.isdigit()]
    porta = int(nums[0]) if nums else 8000
    srv = Servidor(("127.0.0.1", porta), Handler)
    url = f"http://localhost:{porta}/"
    print(f"Servindo {PASTA} em {url}  (Ctrl+C para parar)")
    if "--abrir" in sys.argv:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
