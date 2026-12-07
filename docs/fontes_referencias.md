# Fontes de referência baixadas (`dados/referencias/`)

| Arquivo / pasta | Fonte | Ano / versão | Baixado em | Uso |
|---|---|---|---|---|
| `ibge_malha_municipal_2025/BR_Municipios_2025.shp` (zip de 237 MB, 5.573 feições, SIRGAS 2000 – EPSG:4674) | IBGE, Malha Municipal: https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_municipais/municipio_2025/Brasil/BR_Municipios_2025.zip | Malha Municipal 2025 (arquivos de fev/2026) | 2026-12-02 | teste ponto-em-polígono do município informado (`pipeline/02_gerar_publico.py`, categorias `fora_do_municipio` e `na_divisa_municipal`) |
| `CISTERNAS_Manual_de_Marca.pdf` (22,7 MB) | MDS: https://mds.gov.br/webarquivos/MDS/5_Noticias_e_Conteudo/Marcas_e_Manuais/CISTERNAS/CISTERNAS_Manual_de_Marca.pdf | — | 2026-12-02 | regras da marca no site (ver `site/README.md` e `docs/pendencias_aprovacao_mds.md`) |
| `CISTERNAS_Versões_da_marca/` | fornecido pelo usuário | — | 2026-12-02 | versões cinza, positiva e negativa da marca |

| `unidades_territoriais/funai/tis_poligonais.*` (zip de 22 MB, 667 feições, SIRGAS 2000 – EPSG:4674) | FUNAI, GeoServer, camada `Funai:tis_poligonais` (link da página https://www.gov.br/funai/pt-br/atuacao/terras-indigenas/geoprocessamento-e-mapas). O servidor recusa download automático (HTTP 403): baixar pelo navegador | situação na data do download | 2026-12-06 | poligonais das Terras Indígenas (`pipeline/08_gerar_unidades_territoriais.py`) |
| `unidades_territoriais/cnuc/cnuc_2025_08.*` (zip de 46 MB, 3.122 feições, EPSG:4674) | MMA, Cadastro Nacional de Unidades de Conservação (CNUC): https://dados.mma.gov.br/dataset/unidadesdeconservacao (recurso "Polígono CNUC 2025_08") | ago/2025 (a mais recente com poligonal no portal; as de 2026 só têm CSV) | 2026-12-06 | poligonais de FLONA, RESEX e RDS (`08`) |
| `Dados_SIG/TB_UNIDADE_TERRITORIAL_*.csv`, `TB_TIPO_UNIDADE_TERRITORIAL_*.csv` | SIG Cisternas (fornecido pelo usuário) | extração de 06/12/2026 | 2026-12-06 | lista de unidades e tipos do filtro (`08`) |
| `unidades_territoriais/ibge_tq/` (zip de 2,2 MB, 495 territórios, EPSG:4674) | IBGE, Censo 2022, Territórios Quilombolas oficialmente delimitados (2ª apuração): https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/Quilombolas_Primeiros_resultados_do_universo/Arquivos_geoespaciais_vetoriais_2a_apuracao_20231222/BR_TQ_2a_apuracao_20231222.zip | situação em 31/07/2022 | 2026-12-06 | poligonais e lista das comunidades quilombolas: os 495 territórios entram no filtro, além da lista do SIG (`08`) |

Territórios quilombolas: o acervo fundiário do INCRA (certificacao.incra.gov.br e acervofundiario.incra.gov.br) não respondeu em 06/12/2026; por isso a fonte é o IBGE. A única comunidade quilombola da lista do SIG, "Paraná De Baixo" (Óbidos-PA), corresponde ao território "Nossa Senhora da Graça" do IBGE: os 24 registros dela caem todos nessa poligonal, que não contém outros pontos (apelido em `[referencias.unidades]` do `config.toml`).

O site também busca contornos de município e UF sob demanda na API de malhas do IBGE (`servicodados.ibge.gov.br/api/v3/malhas`), só para desenhar no mapa.
