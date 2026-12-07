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
| `[referencias.sig]` | tabelas do SIG Cisternas (entidades parceiras, executoras e municípios) usadas nos rótulos de parceria e contrato |

## Etapas

| # | Script | Entrada → Saída | Tempo* |
|---|---|---|---|
| 01 | `01_perfil_csv.py` | CSV bruto → `dados/processados_privado/perfil_csv.json` (agregados) e o perfil em `docs/dicionario_dados.md` | ~30 s |
| 02 | `02_gerar_publico.py` | base bruta → `dados/publicos/cisternas_publico.parquet` (todas as linhas) e `dados/publicos/cisternas_pontos.fgb` (linhas com coordenada) | ~2 min |
| 03 | `03_gerar_tiles.py` | parquet público → `site/tiles/cisternas.pmtiles` | ~35 min |
| 04 | `04_gerar_resumo.py` | parquet público → `site/data/resumo.json` (listas dos menus) e `site/data/cubo.bin.gz` (contagens do totalizador) | ~5 s |

| 08 | `08_gerar_unidades_territoriais.py` | lista do SIG + poligonais FUNAI/CNUC + parquet público + `resumo.json` → `site/data/unidades.json`, `unidades_cubo.bin.gz`, `unidades_ids.json`, `unidades/*.geojson` | ~25 s |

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

### Parcerias e contratos (04)

O 04 monta os rótulos dos filtros de parceria e contrato:

- **Parceria** = instrumento (`NU_INSTRUMENTO` + `ANO_INSTRUMENTO`), sempre de uma única parceira. Rótulo `Ano - UF - nº - nome resumido`, do ano mais recente para o mais antigo.
- **Contrato** = `NU_CONTRATO/ANO_CONTRATO` + executora. Rótulo `nome resumido - nº/ano`. Nos tiles, ele é identificado por `CONTRATO` + `SG_ENTIDADE_EXECUTORA` + `SG_ENTIDADE_PARCEIRA`, por isso não é preciso regerar os tiles.
- **UF** = UF da sede da entidade parceira, pelo município da sede no SIG (`TB_MUNICIPIO`, código IBGE).
- **Nome resumido:** para município, o nome sem "Município de" (a sigla do SIG é cortada em 20 caracteres); para as demais entidades, a sigla sem o prefixo "UF - " e sem o sufixo " - UF".

As tabelas do SIG ficam em `dados/referencias/Dados_SIG/` (local, fora do Git). Só se leem colunas institucionais (CNPJ, nome, sigla, município da sede). A tabela de executoras também traz nome, CPF, telefone e e-mail do representante legal, que **nunca** são lidos. Sem as tabelas, o 04 usa a sigla da base e UF `??`.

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

### 07 — Pontos de zoom baixo com desbaste por pixel (`07_gerar_pontos_zoom_baixo.py`)

```powershell
.venv\Scripts\python pipeline\07_gerar_pontos_zoom_baixo.py
```

**Por que existe.** Os tiles do 03 só têm **todos** os pontos a partir do zoom 9/10. Nos zooms baixos, o GDAL descarta pontos para limitar o tamanho de cada tile, e descarta mais nas áreas densas:

| Zoom | Pontos guardados nos tiles |
|---|---|
| z3 | 6 % |
| z5 | 10 % |
| z7 | 34 % |
| z8 | 72 % |

Isso deixava a densidade visual enganosa.

**O que gera.** Para cada zoom de 0 a 8, guarda **um ponto real por pixel** (tile de 256 px) para cada combinação de UF, modelo, ano e "visível pelo seletor". Os pontos ficam na posição original: nenhum é movido nem criado. Os arquivos têm só os atributos ID, UF, MOD, ANO e VIS.

| Zoom | Pontos | Tamanho |
|---|---|---|
| z0 | 14.853 | 0,2 MB |
| z3 | 78.424 | 1,0 MB |
| z5 | 212.473 | 2,6 MB |
| z7 | 467.823 | 6,1 MB |
| z8 | 606.795 | 7,9 MB |

No total, são cerca de 25 MB, e o maior tile tem cerca de 1,5 MB.

**Alternativas avaliadas (dez/2026).**
- GDAL sem descarte: um único tile chegava a 20–28 MB nos zooms 3 e 5, o que é inviável para web.
- Mapa de calor de densidade: o usuário rejeitou.
- tippecanoe: indisponível sem instalar software.

### Unidades territoriais especiais (08)

Rode depois do 04 (usa os índices de `resumo.json`). A lista de unidades e tipos vem do SIG (`[referencias.unidades]` do `config.toml`); só as unidades ativas (`ST_SITUACAO = S`). No tipo quilombola entram também os 495 territórios do IBGE que não estão na lista do SIG (`incluir_todos_quilombolas_ibge`), com id `ibge-<COD_TQ>`.

- **Poligonais:** Terras Indígenas da FUNAI; FLONA, RESEX e RDS do CNUC/MMA; territórios quilombolas do IBGE (Censo 2022). O casamento é pelo nome sem a categoria e sem acentos; TIs com mais de uma fase (ex.: regularizada + ampliação) têm as poligonais unidas. Fontes em `docs/fontes_referencias.md`.
- **Ponto na unidade:** coordenada dentro da poligonal oficial, só para pontos coerentes com o município informado (não "fora do município"). Unidade sem poligonal: registros que informam a unidade em `NO_UNIDADE_TERRITORIAL_ESPECIAL`.
- **Site:** o totalizador usa `unidades_cubo.bin.gz` (mesmo formato do cubo + coluna `ut`); o mapa filtra os pontos pela lista de IDs da unidade (`unidades_ids.json`), sem regerar os tiles.
