# Fontes de referência baixadas (`dados/referencias/`)

| Arquivo / pasta | Fonte | Ano / versão | Baixado em | Uso |
|---|---|---|---|---|
| `ibge_malha_municipal_2025/BR_Municipios_2025.shp` (zip de 237 MB, 5.573 feições, SIRGAS 2000 – EPSG:4674) | IBGE, Malha Municipal: https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_municipais/municipio_2025/Brasil/BR_Municipios_2025.zip | Malha Municipal 2025 (arquivos de fev/2026) | 2026-12-02 | teste ponto-em-polígono do município informado (`pipeline/02_gerar_publico.py`, categorias `fora_do_municipio` e `na_divisa_municipal`) |
| `CISTERNAS_Manual_de_Marca.pdf` (22,7 MB) | MDS: https://mds.gov.br/webarquivos/MDS/5_Noticias_e_Conteudo/Marcas_e_Manuais/CISTERNAS/CISTERNAS_Manual_de_Marca.pdf | — | 2026-12-02 | regras da marca no site (ver `site/README.md` e `docs/pendencias_aprovacao_mds.md`) |
| `CISTERNAS_Versões_da_marca/` | fornecido pelo usuário | — | 2026-12-02 | versões cinza, positiva e negativa da marca |

O site também busca contornos de município e UF sob demanda na API de malhas do IBGE (`servicodados.ibge.gov.br/api/v3/malhas`), só para desenhar no mapa.
