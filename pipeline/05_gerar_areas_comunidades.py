"""
05_gerar_areas_comunidades.py — Área contínua estimada de cada comunidade.

Para cada município (CO_IBGE) + comunidade (NO_COMUNIDADE normalizada: maiúsculas,
sem acento, espaços aparados), desenha um polígono arredondado envolvendo os pontos
da comunidade, descartando pontos muito distantes do grupo.

IMPORTANTE: é só uma camada extra. Nenhuma coordenada é alterada (nem no parquet,
nem nos tiles); os pontos descartados continuam no mapa na posição original.

Etapas:
  1. Pontos usados: com coordenada e sem problema grave (exclui QUALIDADE_COORD
     sem_coordenada, fora_brasil_*, magnitude_impossivel, invertida, lat_igual_lon,
     fora_do_municipio; na_divisa_municipal entra). Coordenadas repetidas contam uma vez.
  2. Projeção métrica: SIRGAS 2000 / UTM do fuso da mediana do município.
  3. DBSCAN: eps = EPS_FATOR × mediana da distância ao vizinho mais próximo, limitado a
     [EPS_MIN, EPS_MAX]; min_samples = 2. Mantém o maior grupo, todo grupo com
     >= FRACAO_MIN dos pontos e (iterativamente) todo grupo a <= PROX_M dos já mantidos;
     o resto (pontos isolados e grupos distantes) é "descartado" (fora da área).
  4. Forma: um único concave hull (ratio = RATIO) dos pontos mantidos + buffer de
     BUFFER_M + suavização (fechamento +SUAVE_M/-SUAVE_M) + simplificação.
     1 ponto -> círculo; 2 pontos -> linha com buffer.
Saída: site/data/comunidades/{CO_IBGE}.geojson (um por município) e
       site/data/comunidades/_resumo.json (estatísticas agregadas).

Uso:
    .venv\\Scripts\\python pipeline\\05_gerar_areas_comunidades.py [--config pipeline\\config.toml]
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import time
import tomllib
import unicodedata
from pathlib import Path

import duckdb
import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import MultiPoint, Point, mapping
from sklearn.cluster import DBSCAN
from sklearn.neighbors import NearestNeighbors
from scipy.spatial import cKDTree

RAIZ = Path(__file__).resolve().parents[1]
SAIDA = RAIZ / "site" / "data" / "comunidades"

# Parâmetros
EPS_FATOR = 5.0
EPS_MIN, EPS_MAX = 2000.0, 5000.0
PROX_M = 5000.0   # grupo menor também entra se estiver a <= PROX_M da área já mantida
MIN_SAMPLES = 2
FRACAO_MIN = 0.20
RATIO = 0.3
BUFFER_M = 250.0
SUAVE_M = 300.0
SIMPLIFICA_M = 15.0
CASAS = 5
EXCLUIR = ("sem_coordenada", "fora_brasil_lat_eh_lon", "fora_brasil_duas_latitudes", "fora_brasil_outros",
           "magnitude_impossivel", "invertida", "lat_igual_lon", "fora_do_municipio")


def caminho(p: str | Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else RAIZ / p


def normalizar(s: str) -> str:
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s).strip().upper()


def cpf_valido(s: str) -> bool:
    if len(s) != 11 or not s.isdigit() or s == s[0] * 11:
        return False
    d = [int(x) for x in s]
    return all((sum(d[j] * (i + 1 - j) for j in range(i)) * 10) % 11 % 10 == d[i] for i in (9, 10))


_transf: dict[int, tuple[Transformer, Transformer]] = {}


def transformadores(lon_med: float):
    zona = int((lon_med + 180) // 6) + 1
    epsg = 31960 + zona  # SIRGAS 2000 / UTM zone NNS
    if epsg not in _transf:
        _transf[epsg] = (Transformer.from_crs(4326, epsg, always_xy=True),
                         Transformer.from_crs(epsg, 4326, always_xy=True))
    return _transf[epsg]


def area_da_comunidade(xy_unicos: np.ndarray, peso: np.ndarray):
    """xy_unicos: coordenadas métricas distintas; peso: nº de tecnologias em cada uma.
    Retorna (geometria métrica, máscara dos pontos mantidos, eps)."""
    n = len(xy_unicos)
    if n == 1:
        return Point(xy_unicos[0]).buffer(BUFFER_M, quad_segs=8), np.ones(1, bool), None
    nn = NearestNeighbors(n_neighbors=2).fit(xy_unicos)
    dist = nn.kneighbors(xy_unicos)[0][:, 1]
    eps = float(np.clip(EPS_FATOR * np.median(dist), EPS_MIN, EPS_MAX))
    rot = DBSCAN(eps=eps, min_samples=MIN_SAMPLES).fit(xy_unicos, sample_weight=None).labels_
    grupos = [g for g in set(rot) if g >= 0]
    total = peso.sum()
    if grupos:
        tam = {g: peso[rot == g].sum() for g in grupos}
        maior = max(tam, key=tam.get)
        manter = {g for g in grupos if g == maior or tam[g] >= FRACAO_MIN * total}
        mudou = True
        while mudou:  # agrega grupos próximos da área mantida
            mudou = False
            arvore = cKDTree(xy_unicos[np.isin(rot, list(manter))])
            for g in grupos:
                if g not in manter and arvore.query(xy_unicos[rot == g])[0].min() <= PROX_M:
                    manter.add(g)
                    mudou = True
        mask = np.isin(rot, list(manter))
    else:  # todos isolados: fica o ponto mais central
        c = np.median(xy_unicos, axis=0)
        mask = np.zeros(n, bool)
        mask[np.argmin(((xy_unicos - c) ** 2).sum(1))] = True
    pts = xy_unicos[mask]
    # Uma única área contínua envolvendo todos os pontos mantidos.
    if len(pts) == 1:
        geo = Point(pts[0]).buffer(BUFFER_M, quad_segs=8)
    else:
        geo = shapely.concave_hull(MultiPoint([tuple(p) for p in pts]), ratio=RATIO).buffer(BUFFER_M, quad_segs=8)
    geo = geo.buffer(SUAVE_M, quad_segs=8).buffer(-SUAVE_M, quad_segs=8)
    return geo.simplify(SIMPLIFICA_M), mask, eps


def arredondar(coords):
    if isinstance(coords[0], (float, int)):
        return [round(coords[0], CASAS), round(coords[1], CASAS)]
    return [arredondar(c) for c in coords]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(RAIZ / "pipeline" / "config.toml"))
    args = ap.parse_args()
    cfg = tomllib.loads(caminho(args.config).read_text(encoding="utf-8"))
    col = cfg["colunas"]
    lat, lon = col.get("latitude_saida", col["latitude"]), col.get("longitude_saida", col["longitude"])
    pq = caminho(cfg["saida"]["parquet"]).as_posix()
    t0 = time.time()

    con = duckdb.connect()
    excl = ", ".join(f"'{e}'" for e in EXCLUIR)
    df = con.sql(f"""
        SELECT CO_IBGE AS cod, NO_COMUNIDADE AS com, ID_TEC_SOC_CONSTRUIDA AS id,
               coalesce("{lat}", 'NaN'::DOUBLE) AS lat, coalesce("{lon}", 'NaN'::DOUBLE) AS lon,
               coalesce(QUALIDADE_COORD NOT IN ({excl}), false) AS usar
        FROM read_parquet('{pq}') WHERE NO_COMUNIDADE IS NOT NULL ORDER BY cod""").fetchnumpy()
    df["chave"] = np.array([normalizar(c) for c in df["com"]], dtype=object)

    if SAIDA.exists():
        shutil.rmtree(SAIDA)
    SAIDA.mkdir(parents=True)

    est = {"comunidades": 0, "com_area": 0, "tecnologias": 0, "na_area": 0, "descartadas": 0,
           "fora_por_qualidade": 0, "arquivos": 0}
    cods = df["cod"]
    limites = np.flatnonzero(np.r_[True, cods[1:] != cods[:-1], True])
    for a, b in zip(limites[:-1], limites[1:]):
        cod = cods[a]
        sl = slice(a, b)
        chave, com, ids = df["chave"][sl], df["com"][sl], df["id"][sl]
        la, lo, usar = df["lat"][sl], df["lon"][sl], df["usar"][sl]
        ok_geo = usar & ~np.isnan(la) & ~np.isnan(lo)
        if ok_geo.any():
            ida, volta = transformadores(float(np.median(lo[ok_geo])))
        feats = []
        for k in np.unique(chave):
            m = chave == k
            est["comunidades"] += 1
            n_total = int(m.sum())
            est["tecnologias"] += n_total
            g = m & ok_geo
            est["fora_por_qualidade"] += n_total - int(g.sum())
            if not g.any():
                continue
            x, y = ida.transform(lo[g], la[g])
            xy = np.column_stack([x, y])
            uniq, inv, peso = np.unique(xy, axis=0, return_inverse=True, return_counts=True)
            geo, mask_u, eps = area_da_comunidade(uniq, peso)
            mask = mask_u[inv.ravel()]
            n_area, n_desc = int(mask.sum()), int((~mask).sum())
            est["com_area"] += 1
            est["na_area"] += n_area
            est["descartadas"] += n_desc
            gx = shapely.transform(geo, lambda c: np.column_stack(volta.transform(c[:, 0], c[:, 1])))
            nomes, cont = np.unique(com[m], return_counts=True)
            feats.append({
                "type": "Feature",
                "properties": {
                    "chave": k, "comunidade": str(nomes[np.argmax(cont)]),
                    "n_total": n_total, "n_na_area": n_area, "n_descartados": n_desc,
                    "n_sem_coord_ou_problema": n_total - int(g.sum()),
                    "area_km2": round(geo.area / 1e6, 3),
                    "eps_m": None if eps is None else round(eps),
                    "ids_descartados": [int(i) for i in ids[g][~mask]],
                    # Posição ORIGINAL (sem arredondar) dos pontos descartados, para destacá-los.
                    "descartados": [[float(x_), float(y_)] for x_, y_ in zip(lo[g][~mask], la[g][~mask])],
                },
                "geometry": {"type": mapping(gx)["type"], "coordinates": arredondar(mapping(gx)["coordinates"])},
            })
        if feats:
            txt = json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False, separators=(",", ":"))
            (SAIDA / f"{cod}.geojson").write_text(txt, encoding="utf-8")
            est["arquivos"] += 1

    # Verificação de privacidade (todas as saídas).
    falhas = 0
    pessoais = col["pessoais"]
    for f in SAIDA.glob("*.geojson"):
        t = f.read_text(encoding="utf-8")
        falhas += sum(cpf_valido(s) for s in re.findall(r"(?<!\d)\d{11}(?!\d)", t))
        falhas += sum(p in t for p in pessoais)
    est["segundos"] = round(time.time() - t0, 1)
    est["bytes_total"] = sum(f.stat().st_size for f in SAIDA.glob("*.geojson"))
    est["parametros"] = {"prox_m": PROX_M, "eps": f"{EPS_FATOR} x mediana vizinho mais próximo, limitado a [{EPS_MIN:.0f}, {EPS_MAX:.0f}] m",
                         "min_samples": MIN_SAMPLES, "fracao_min_grupo": FRACAO_MIN, "concave_ratio": RATIO,
                         "buffer_m": BUFFER_M, "suavizacao_m": SUAVE_M, "simplificacao_m": SIMPLIFICA_M,
                         "casas_decimais": CASAS}
    (SAIDA / "_resumo.json").write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(est, ensure_ascii=False, indent=1))
    if falhas:
        print(f"VERIFICAÇÃO DE PRIVACIDADE: FALHOU ({falhas} ocorrências)")
        sys.exit(1)
    print("VERIFICAÇÃO DE PRIVACIDADE: OK")


if __name__ == "__main__":
    main()
