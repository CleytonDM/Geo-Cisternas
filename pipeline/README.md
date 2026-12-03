# pipeline/

Scripts que transformam o CSV bruto em dados para o mapa. Todo o processamento é local.
Os dados pessoais (LGPD) só existem em `dados/brutos_privado/` e `dados/processados_privado/`.

## Preparar o ambiente (uma vez)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install duckdb numpy pyarrow pyogrio
```

O `pyogrio` já traz o GDAL embutido (3.12 nos testes), com os drivers FlatGeobuf e
**PMTiles**. Por isso não é preciso instalar tippecanoe, WSL nem conda.

## Configuração: `config.toml`

Concentra tudo o que muda de uma base para outra:

| Seção | O que define |
|---|---|
| `[entrada]` | arquivo de entrada (`.csv` ou `.parquet`), delimitador e aspas |
| `[colunas]` | nomes das colunas de latitude/longitude na entrada e na saída, coluna de ID, coluna do código IBGE, **lista de colunas pessoais** a remover e outras colunas a descartar |
| `[tipos]` | colunas convertidas para timestamp/inteiro (as demais ficam como texto) |
| `[qualidade]` | retângulo do Brasil, nº mínimo de casas decimais, malha municipal do IBGE (caminho e colunas) e tolerância de divisa (m) |
| `[saida]` | caminhos do parquet público, do FlatGeobuf de pontos e do PMTiles |
| `[tiles]` | nome da camada, zooms e atributos levados para os tiles |

## Etapas

| # | Script | Entrada → Saída | Tempo* |
|---|---|---|---|
| 01 | `01_perfil_csv.py` | CSV bruto → `dados/processados_privado/perfil_csv.json` (agregados) e o perfil em `docs/dicionario_dados.md` | ~30 s |
| 02 | `02_gerar_publico.py` | base bruta → `dados/publicos/cisternas_publico.parquet` (todas as linhas) e `dados/publicos/cisternas_pontos.fgb` (linhas com coordenada) | ~2 min |
| 03 | `03_gerar_tiles.py` | parquet público → `site/tiles/cisternas.pmtiles` | ~35 min |
| 04 | `04_gerar_resumo.py` | parquet público → `site/data/resumo.json` (listas dos menus) e `site/data/cubo.bin.gz` (contagens do totalizador) | ~5 s |

\* Tempo medido na máquina de desenvolvimento com 1,36 milhão de linhas.

```powershell
.venv\Scripts\python pipeline\01_perfil_csv.py
```

```powershell
.venv\Scripts\python pipeline\02_gerar_publico.py
```

```powershell
.venv\Scripts\python pipeline\03_gerar_tiles.py
```

```powershell
.venv\Scripts\python pipeline\04_gerar_resumo.py
```

Depois, para ver o mapa, use `servir.bat` na raiz (ver `site/README.md`).

### O que o 02 faz

- Remove as colunas de `[colunas].pessoais` e `[colunas].remover`.
- Converte latitude e longitude para `DOUBLE` **sem alterar o valor**. Isso só tira o apóstrofo e troca a vírgula decimal por ponto. Se a entrada já vier numérica, ela é usada como está.
- **Não corrige coordenadas.** Classifica cada linha em `QUALIDADE_COORD` e marca cada problema em `FLAG_*` (ver `docs/dicionario_dados.md`).
- **Teste ponto-em-polígono** com a malha municipal do IBGE (`[qualidade].malha_municipal`, com STRtree do shapely). Para cada ponto, grava `CO_IBGE_PONTO` (onde o ponto cai), `NO_MUNICIPIO_PONTO` e `DIST_LIMITE_MUN_M` (distância geodésica até o limite do município informado). Um ponto fora do município, mas a até `tolerancia_divisa_m` (1 km), vira `na_divisa_municipal` (aviso leve); além disso, vira `fora_do_municipio`.
- **Verificação de privacidade** no fim, que encerra com `exit 1` em caso de falha:
  - nenhuma coluna pessoal pode aparecer no parquet, no FGB ou no PMTiles;
  - nenhuma coluna do parquet ou do FGB pode ter valor com formato de CPF válido (11 dígitos, ou `999.999.999-99`, com dígito verificador correto).

  Para rodar só a verificação: `--so-verificar`.

### O que o 03 faz

Leva para os tiles só os pontos com coordenada representável em Web Mercator (|lat| ≤ 85,05). Os pontos com "magnitude impossível" ficam só no parquet e no FGB. Os atributos são apenas os de `[tiles].atributos`, mais os calculados em `[tiles.calculados]`, como `CONTRATO` = "nº/ano". O arquivo é gerado como `.novo.pmtiles` e só substitui o definitivo se a verificação passar, então o site continua funcionando durante a geração. No zoom máximo (14) **todos os pontos** ficam no arquivo, e o script confere contando os IDs (`exit 1` se faltar algum). Nos zooms baixos o GDAL descarta pontos quando o tile passa de `MAX_SIZE`/`MAX_FEATURES`.

## Como trocar a base (ex.: coordenadas corrigidas)

1. Coloque o novo arquivo em `dados/brutos_privado/` (ou `dados/processados_privado/`).
2. Em `config.toml`, troque `[entrada].arquivo`. Se as colunas de coordenada tiverem outro nome, ajuste `[colunas].latitude` e `[colunas].longitude`. A saída continua com os nomes de `latitude_saida` e `longitude_saida`, então o site não muda. Colunas numéricas são aceitas.
3. Rode 02 e 03. Também dá para não editar o arquivo:

```powershell
.venv\Scripts\python pipeline\02_gerar_publico.py --entrada dados\brutos_privado\base_corrigida.parquet
```

Colunas listadas em `pessoais`/`remover` que não existirem na nova base são ignoradas. Se a nova base tiver **outra coluna pessoal**, ela precisa entrar na lista `pessoais`.

### O que o 04 faz

Gera os dados pequenos do site a partir do parquet público:

- **Listas dos menus:** UFs, municípios (com bbox e comunidades), modelos, parceiras e contratos.
- **Cubo de contagens** por município × modelo × parceira × contrato × dia da data de referência × comunidade × "aparece no mapa". Tem cerca de 640 mil células, 1,5 MB compactado.

As comunidades são agrupadas pelo nome normalizado (o mesmo das áreas do 05). O menu mostra a grafia mais frequente, e o filtro usa todas as grafias. O totalizador do site soma esse cubo conforme os filtros, então o total bate exatamente com o parquet. A data de referência é DT_FIM_CONSTR, com DT_INICIO_CONSTR quando ela é nula. No fim, o 04 verifica se há valores com formato de CPF válido ou nomes de colunas pessoais (`exit 1` se houver).

### 05 — Área contínua de cada comunidade (`05_gerar_areas_comunidades.py`)

```powershell
.venv\Scripts\python pipeline\05_gerar_areas_comunidades.py
```

Gera `site/data/comunidades/{CO_IBGE}.geojson`, um arquivo por município que o site carrega sob demanda, e `site/data/comunidades/_resumo.json` com as estatísticas. Leva cerca de 5 min e as saídas somam aproximadamente 75 MB.

É **só uma camada extra**: nenhuma coordenada é alterada no parquet nem nos tiles. Os pontos descartados continuam no mapa, na posição original, com outro estilo.

1. **Agrupamento:** `CO_IBGE` + `NO_COMUNIDADE` normalizada (maiúsculas, sem acento, espaços aparados).
2. **Pontos usados:** só os com coordenada e sem problema grave. Ficam de fora `sem_coordenada`, `fora_brasil_*`, `magnitude_impossivel`, `invertida`, `lat_igual_lon` e `fora_do_municipio` (`na_divisa_municipal` entra). Coordenadas repetidas contam uma vez na geometria.
3. **Projeção:** SIRGAS 2000 / UTM do fuso do município (EPSG 31960 + fuso).
4. **Descarte de pontos distantes (DBSCAN):**
   - `eps` = **5 ×** a mediana da distância ao vizinho mais próximo, limitado a **[2 km, 5 km]**; `min_samples` = 2.
   - Fica o maior grupo, mais todo grupo com **≥ 20 %** dos pontos, mais (de forma iterativa) todo grupo a **≤ 5 km** dos que já ficaram.
   - O resto (pontos isolados e grupos distantes) é "descartado".

   Os parâmetros sugeridos inicialmente (3×, 500 m–3 km, sem agregar grupos próximos) descartavam 31 % dos pontos e cortavam comunidades rurais espalhadas, como LAGO CENTRAL (Santarém-PA), que se estende por cerca de 3,8 km com casas a até 1,6 km umas das outras.
5. **Forma:**
   - um único *concave hull* (`ratio` 0,3) dos pontos mantidos;
   - *buffer* de 250 m;
   - suavização por fechamento (+300 m / −300 m);
   - simplificação de 15 m;
   - coordenadas com 5 casas decimais.

   Um ponto vira um círculo de 250 m; dois pontos viram a linha entre eles com *buffer*.
6. **Propriedades de cada área:** `comunidade`, `chave`, `n_total`, `n_na_area`, `n_descartados`, `n_sem_coord_ou_problema`, `area_km2`, `eps_m`, `ids_descartados` e `descartados` (posição original dos pontos descartados, sem arredondamento, para destacá-los).
7. **Verificação de privacidade** no fim: nenhum valor com formato de CPF válido e nenhum nome de coluna pessoal (`exit 1` se houver).

### 07 — Densidade pré-agregada para zoom baixo/médio (`07_gerar_densidade.py`)

```powershell
.venv\Scripts\python pipeline_gerar_densidade.py
```

**Por que existe.** Os tiles de pontos do 03 só têm **todos** os pontos a partir do zoom 10. Nos zooms baixos, o GDAL descarta pontos para limitar o tamanho de cada tile:

| Zoom | Pontos guardados nos tiles |
|---|---|
| z3 | 6 % |
| z5 | 10 % |
| z6 | 19 % |
| z7 | 34 % |
| z8 | 72 % |
| z9 | 99,5 % |
| z10+ | 100 % |

Na visão regional, isso deixava a densidade enganosa e fazia o desenho mudar bruscamente entre um zoom e outro.

**O que gera.** Uma grade regular em Web Mercator com a contagem de **todas** as tecnologias com coordenada, em três faixas:

| Arquivo | Célula | Zooms | Tamanho |
|---|---|---|---|
| `densidade_z5.pmtiles` | ~19,6 km | 0–5 | 3,0 MB |
| `densidade_z7.pmtiles` | ~4,9 km | 6–7 | 2,6 MB |
| `densidade_z8.pmtiles` | ~2,4 km | 8–9 | 4,3 MB |

- Cada célula vem quebrada por UF, modelo, ano e VIS (o seletor "ocultar fora do município").
- O script confere que a soma de N em cada zoom é igual ao total de pontos (1.210.340).
- Só publica centros de células e contagens; nenhuma coordenada individual.

**Como o site usa.** Abaixo do zoom 9, o site mostra a densidade como mapa de calor. A partir do zoom 9 mostra cada tecnologia, com transição suave. A densidade respeita UF, modelo, ano e o seletor. Com filtro de município, comunidade, parceria/contrato ou mês/intervalo, o site volta a mostrar os pontos em todos os zooms.

**As "fileiras pontilhadas"** vistas no MA/PI **não estão no dado**: as coordenadas da região não formam grade. Vinham da exibição e somem com a densidade.
