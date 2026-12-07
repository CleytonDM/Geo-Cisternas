# Fontes, atribuições e licenças

O código deste repositório está sob a licença MIT (ver `LICENSE`). **Os dados, os serviços de mapa e a marca listados abaixo não estão cobertos pela MIT.** Eles seguem as licenças e os termos de cada fonte.

## Dados

| Fonte | O que é usado | Licença / termos | Atribuição |
|---|---|---|---|
| **Programa Cisternas, MDS** (Ministério do Desenvolvimento e Assistência Social, Família e Combate à Fome) | Registros das tecnologias sociais construídas. A base bruta tem dados pessoais e **nunca** sai do computador local. Só a versão pública, sem os 6 campos pessoais, é publicada | Dados de governo. A publicação oficial depende do MDS (ver "Aviso" no README) | "Tecnologias: Programa Cisternas / MDS" (no mapa) |
| **IBGE**, Malha Municipal 2025 (`BR_Municipios_2025`) | Teste ponto-em-polígono do município (pipeline) | Dados públicos do IBGE. É preciso citar a fonte | "Malha municipal: IBGE 2025" (no mapa) |
| **FUNAI**, Terras Indígenas (GeoServer, `tis_poligonais`) | Poligonais das TIs: filtro e contorno no mapa (simplificadas ~30 m) | Dados públicos do governo federal; o GeoServer não indica licença formal. É preciso citar a fonte | "Terras Indígenas: FUNAI" (no mapa) |
| **IBGE**, Censo 2022, Territórios Quilombolas oficialmente delimitados | Poligonais das comunidades quilombolas: filtro e contorno no mapa | Dados públicos do IBGE. É preciso citar a fonte | "Territórios quilombolas: IBGE" (no mapa) |
| **MMA**, Cadastro Nacional de Unidades de Conservação (CNUC 2025_08) | Poligonais de FLONA, RESEX e RDS: filtro e contorno no mapa | **Creative Commons Atribuição** (dados.mma.gov.br) | "Unidades de Conservação: CNUC/MMA" (no mapa) |
| **IBGE**, API de malhas v3 | Contorno do município/UF selecionado, carregado no navegador | Dados públicos do IBGE | "Limites: IBGE" (no mapa) |

## Mapas base

| Fonte | Uso | Licença / termos | Atribuição exibida no mapa |
|---|---|---|---|
| **OpenStreetMap contributors**, via **OpenMapTiles** e **OpenFreeMap** (estilo *liberty*) | Modo "Mapa" e rótulos sobre o satélite | Dados OSM: **ODbL 1.0**. Esquema OpenMapTiles: CC-BY 4.0. OpenFreeMap: uso gratuito com atribuição | "OpenFreeMap © OpenMapTiles Data from OpenStreetMap" (vem do próprio estilo) |
| **Esri World Imagery** | Imagem de satélite (padrão) | Termos da Esri (ArcGIS). **O uso em produção precisa ser confirmado** (ver `docs/licencas_mapas_base.md`) | "Powered by Esri \| Imagens: Esri, Maxar, Earthstar Geographics e GIS User Community" |
| **EOX Sentinel-2 cloudless** (alternativa em `site/config.js`, não usada por padrão) | Imagem de satélite alternativa | Versão 2020: **CC BY-NC-SA 4.0** (uso não comercial) | "Sentinel-2 cloudless - s2maps.eu by EOX IT Services GmbH (dados Copernicus Sentinel 2020)" |

## Software

| Componente | Uso | Licença |
|---|---|---|
| MapLibre GL JS 5.24.1 | Mapa no navegador | BSD-3-Clause |
| PMTiles (JS) 4.5.0 | Leitura dos tiles por HTTP Range | BSD-3-Clause |
| DuckDB | Pipeline (perfil, base pública, resumo) | MIT |
| GDAL 3.12 (via pyogrio) | FlatGeobuf e PMTiles | MIT |
| pyogrio | Leitura e escrita de dados geográficos | MIT |
| Shapely 2 / GEOS | Áreas de comunidades, ponto-em-polígono | BSD-3-Clause / LGPL-2.1 (GEOS) |
| pyproj / PROJ | Projeções (UTM, geodésica) | MIT |
| scikit-learn | DBSCAN (áreas de comunidades) | BSD-3-Clause |
| NumPy, PyArrow, SciPy, pandas | Processamento | BSD-3-Clause / Apache-2.0 |
| PyMuPDF | Extração vetorial da marca a partir do manual (uso local) | AGPL-3.0 (só usado localmente; não é distribuído) |
| Playwright | Testes do site | Apache-2.0 |

## Marca do Programa Cisternas

Os arquivos `site/img/cisternas_*.svg` reproduzem a marca do **Programa Cisternas**, de titularidade do **MDS**. Eles foram extraídos sem alteração do *Manual de Marca* e do arquivo de versões da marca. O uso segue o manual e **depende de aprovação** da equipe de publicidade do MDS (marcas@cidadania.gov.br). As pendências estão em `docs/pendencias_aprovacao_mds.md`.
