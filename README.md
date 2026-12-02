# Geo-Cisternas: mapa das tecnologias sociais do Programa Cisternas

> ⚠️ **Piloto não oficial.** Este projeto é um protótipo técnico. **Não é um produto oficial** do Ministério do Desenvolvimento e Assistência Social, Família e Combate à Fome (MDS) nem do Programa Cisternas. Os dados, a marca e as imagens de satélite usadas aqui dependem de autorização e confirmação de licença antes de qualquer divulgação oficial (ver [Pendências](#pendências-antes-da-divulgação-oficial)).

![Visão inicial do mapa: Brasil com as tecnologias do Programa Cisternas](docs/capturas_publicas/01_visao_inicial_brasil.png)

Mapa web, no estilo do Google Maps, que mostra a localização e os dados das tecnologias
sociais construídas pelo Programa Cisternas. Usa só software livre e dados abertos.

Plano do projeto: https://claude.ai/artifact/2ju8CJGEtNvABYhEwjxr4X

## Como os dados fluem

```
CSV bruto (nome, CPF, endereço)  ->  pipeline  ->  dados públicos (sem dados pessoais)  ->  PMTiles  ->  site
dados/brutos_privado/                pipeline/     dados/publicos/                          site/tiles/   site/
```

## Pastas

| Pasta | Para que serve | Vai para o Git? | Vai para o site público? |
|---|---|---|---|
| `dados/brutos_privado/` | **Coloque aqui o CSV das cisternas** (43 campos, ~1,4 mi linhas). | Não | Nunca |
| `dados/processados_privado/` | Dados limpos e convertidos (ex.: Parquet) que ainda têm dados pessoais. Uso interno. | Não | Nunca |
| `dados/publicos/` | Dados já sem nome, CPF e endereço, prontos para publicar. | Não (são gerados) | Sim, via tiles |
| `dados/referencias/` | Malhas baixadas: IBGE (UF, municípios, semiárido), FUNAI, INCRA, ICMBio. | Não (são baixadas) | Sim, via tiles |
| `pipeline/` | Scripts que leem o CSV, limpam, removem dados pessoais e geram os tiles. | Sim | Não |
| `site/` | Aplicação web (HTML + MapLibre GL JS). | Sim | Sim |
| `site/tiles/` | Arquivos `.pmtiles` gerados pelo pipeline. | Não (grandes) | Sim |
| `docs/` | Dicionário de dados, decisões e anotações do projeto. | Sim | Não |

## Regras de proteção de dados (LGPD)

- Nome, CPF, NIS, telefone e endereço **nunca** saem de `dados/brutos_privado/` e
  `dados/processados_privado/`.
- Só o pipeline escreve em `dados/publicos/`, e ele remove os campos pessoais antes.
- O `.gitignore` bloqueia CSV, Excel, Parquet e as pastas privadas. Não force
  (`git add -f`) arquivos de dados.

## Arquitetura

```
 computador local (privado)                                   publicado
 ───────────────────────────────────────────────              ─────────────────────────────────────────
 dados/brutos_privado/*.csv ──► pipeline/01..05 (Python) ──►  site/tiles/cisternas.pmtiles  ─┐
 (dados pessoais: nunca saem)    DuckDB · GDAL · shapely      site/data/ (resumo, cubo,       ├─► Cloudflare R2 (HTTP Range + CORS)
                                 remove campos pessoais        áreas das comunidades)        ─┘          ▲
                                                                                                          │ lê os dados
                                                              site/ (HTML + JS + CSS) ──────► GitHub Pages ┘
```

| Etapa | Script | Saída |
|---|---|---|
| 01 | `pipeline/01_perfil_csv.py` | perfil do CSV bruto, só com agregados (`docs/dicionario_dados.md`) |
| 02 | `pipeline/02_gerar_publico.py` | base pública sem campos pessoais, com qualidade da coordenada e teste de município (IBGE) |
| 03 | `pipeline/03_gerar_tiles.py` | `site/tiles/cisternas.pmtiles` (GDAL, via pyogrio) |
| 04 | `pipeline/04_gerar_resumo.py` | `site/data/resumo.json` e `site/data/cubo.bin.gz` (menus e totalizador) |
| 05 | `pipeline/05_gerar_areas_comunidades.py` | `site/data/comunidades/*.geojson` (área estimada de cada comunidade) |
| 06 | `pipeline/06_publicar_r2.py` | envio dos arquivos públicos para o Cloudflare R2 |

Detalhes em [`pipeline/README.md`](pipeline/README.md) e [`site/README.md`](site/README.md).

## Como rodar

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install duckdb numpy pyarrow pyogrio shapely pyproj scikit-learn scipy pandas boto3 playwright
```

1. Coloque o CSV em `dados/brutos_privado/` e a malha municipal do IBGE em `dados/referencias/` (ver `docs/fontes_referencias.md`).
2. Rode o pipeline em ordem: `01` → `02` → `03` → `04` → `05` (comandos em `pipeline/README.md`).
3. Abra o site localmente com **`servir.bat`**, que abre http://localhost:8000. Localmente, o site lê `site/tiles` e `site/data`. No GitHub Pages, lê do R2 (`DADOS_BASE_URL` em `site/config.js`).
4. Testes: `.venv\Scripts\python testes\teste_site.py` (com o servidor rodando).
5. Ative a barreira de commits: `git config core.hooksPath .githooks`.

## Proteção de dados (LGPD)

- **Nunca saem do computador:** a base bruta (`dados/brutos_privado/`) e os intermediários (`dados/processados_privado/`). Eles têm nome, CPF, NIS e código familiar.
- **Campos removidos de toda saída pública:** `ID_BENEFICIARIO`, `NO_BENEFICIARIO`, `NU_CPF`, `CO_FAMILIAR_FAM`, `NU_NIS_BENEFICIARIO` e `TP_SEXO`.
- Cada script do pipeline termina com uma **verificação automática**: falha se encontrar uma coluna pessoal ou um valor com formato de CPF válido.
- O `.gitignore` deixa fora todas as pastas de dados, os tiles e os dados do site. O hook `.githooks/pre-commit` (`pipeline/verificar_commit.py`) **barra commits** com CPF válido, colunas pessoais ou arquivos de dados.
- **Decisão registrada:** o mapa mostra o ponto exato de cada tecnologia, a comunidade e o número de pessoas da família. Isso precisa ser validado pelo controlador dos dados (MDS) antes de qualquer divulgação oficial. Ver `docs/dicionario_dados.md`, seção 8.

## Capturas

| Ceará, com cor por modelo | Filtros ativos no menu |
|---|---|
| ![Ceará com cores por modelo](docs/capturas_publicas/02_uf_ceara_cores_por_modelo.png) | ![Menu com filtros ativos](docs/capturas_publicas/03_menu_filtros_ativos.png) |

## Fontes e atribuições

- **Dados das tecnologias sociais:** Programa Cisternas, MDS.
- **Limites municipais:** IBGE, Malha Municipal 2025, e API de malhas do IBGE.
- **Mapa base e rótulos:** © colaboradores do OpenStreetMap (ODbL), via OpenMapTiles e OpenFreeMap.
- **Imagem de satélite:** Esri World Imagery. Powered by Esri; imagens de Esri, Maxar, Earthstar Geographics e GIS User Community. A alternativa configurável é o EOX Sentinel-2 cloudless (CC BY-NC-SA 4.0).
- **Software:**
  - no navegador: MapLibre GL JS (BSD-3) e PMTiles (BSD-3);
  - no pipeline: DuckDB, GDAL/pyogrio, Shapely/GEOS, pyproj/PROJ, scikit-learn, NumPy, PyArrow e pandas, cada um com sua licença.
- **Marca do Programa Cisternas:** pertence ao MDS. O uso segue o Manual de Marca e depende de aprovação (`docs/pendencias_aprovacao_mds.md`).

A lista completa, com as licenças, está em [`docs/ATRIBUICOES.md`](docs/ATRIBUICOES.md).

## Licença

O **código** está sob a licença [MIT](LICENSE). **Os dados** (Programa Cisternas/MDS, IBGE, OpenStreetMap etc.), **os serviços de mapa** e **a marca do Programa Cisternas** **não** estão cobertos pela MIT. Eles seguem as licenças e as regras das fontes (ver `docs/ATRIBUICOES.md`).

## Pendências antes da divulgação oficial

- Autorização do MDS para publicar os dados, incluindo o ponto exato, a comunidade e o número de pessoas por família.
- Aprovação do uso da marca no mapa (`docs/pendencias_aprovacao_mds.md`).
- Confirmação da licença da imagem de satélite (`docs/licencas_mapas_base.md`).
