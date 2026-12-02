# Dicionário de dados — Tecnologias sociais do Programa Cisternas (extração bruta)

> **LGPD.** Este documento contém apenas metadados e estatísticas agregadas. Não há nenhum valor de campo pessoal (nome, CPF, NIS, código familiar, endereço, ponto individual de coordenada). O arquivo bruto fica só em `dados/brutos_privado/` e nunca vai para o Git.
>
> Gerado por [`pipeline/01_perfil_csv.py`](../pipeline/01_perfil_csv.py). Os agregados completos ficam em `dados/processados_privado/perfil_csv.json`, que é local e não é versionado.

## 1. Metadados do arquivo

| Item | Valor |
|---|---|
| Nome | `_WITH_RESP_FAMILIAR_FORMATO_AS_SELECT_TCB_PK_TEC_CONSTR_BENEF_TC_202612021132.csv` |
| Tamanho | 578.193.057 bytes (≈ 551 MiB) |
| Data de extração | 2026-12-02 (campo `DH_GERACAO` = 2026-12-02 11:33:09 -0300, valor único) |
| Codificação | UTF-8, **sem BOM** (0 linhas com UTF-8 inválido) |
| Separador | vírgula `,` |
| Aspas | todos os campos entre aspas duplas `"`; aspas internas escapadas como `""` |
| Cabeçalho | sim, 1 linha com os nomes dos 43 campos |
| Fim de linha | CRLF (`\r\n`) |
| Registros de dados | **1.355.701** (1.355.703 linhas físicas: 1 cabeçalho e 1 registro com quebra de linha dentro de um campo entre aspas) |
| Registros com nº de campos ≠ 43 | **0** |
| Linhas duplicadas exatas | 0 |
| Granularidade | 1 linha = 1 tecnologia social construída (`ID_TEC_SOC_CONSTRUIDA` é único em todas as linhas). Ela traz o beneficiário (família) ou, nas tecnologias escolares, a escola. |
| Valores nulos | campo vazio `""` (lido como nulo). Nenhum campo tem string só com espaços. |

**Leitura recomendada** (DuckDB): `read_csv(..., delim=',', quote='"', escape='"', header=true, all_varchar=true)`. Depois converta os tipos explicitamente, porque as coordenadas vêm como texto com apóstrofo e vírgula decimal (ver §3).

## 2. Campos (43)

Classificação LGPD:
- **PESSOAL**: identifica ou ajuda a identificar uma pessoa física. Nunca publicar, nem em forma de amostra.
- **SENSÍVEL/AVALIAR**: não identifica sozinho, mas permite reidentificar ou ligar bases quando combinado com outros campos. Publicar só agregado, generalizado ou depois de decisão explícita.
- **PÚBLICO**: dado administrativo ou institucional, publicável.

| # | Campo | Tipo inferido | % nulos | Distintos | Classe LGPD | Descrição provável |
|---|---|---|---:|---:|---|---|
| 1 | `CO_IBGE` | texto, 7 dígitos | 0,00 % | 1.585 | PÚBLICO | Código IBGE do município |
| 2 | `SG_UF` | texto, 2 letras | 0,00 % | 21 | PÚBLICO | Sigla da UF |
| 3 | `NO_MUNICIPIO` | texto | 0,00 % | 1.546 | PÚBLICO | Nome do município |
| 4 | `NO_COMUNIDADE` | texto livre (até 80) | 0,66 % | 57.540 | SENSÍVEL/AVALIAR | Nome da comunidade/localidade rural; é pequena o bastante para ajudar a reidentificar |
| 5 | `TIPO_COMUNIDADE` | categórico | 0,66 % | 4 | PÚBLICO | Tipo de comunidade (Outros, Sertaneja, Quilombola, Indígena) |
| 6 | `ID_TEC_SOC_CONSTRUIDA` | inteiro (1–7 díg.) | 0,00 % | 1.355.701 | SENSÍVEL/AVALIAR | Chave primária da tecnologia construída. É ID interno e permite ligar à base nominal |
| 7 | `NU_MODELO_TECNOLOGIA` | código (ex. `1`, `94`, `31.1`) | 0,00 % | 41 | PÚBLICO | Código do modelo de tecnologia |
| 8 | `SG_TECNOLOGIA` | categórico | 0,00 % | 41 | PÚBLICO | Nome/sigla do modelo de tecnologia (1:1 com o anterior) |
| 9 | `NO_TIPO_USO` | categórico | 0,00 % | 2 | PÚBLICO | Familiar / Comunitário |
| 10 | `NO_TIPO_FINALIDADE` | categórico | 0,00 % | 3 | PÚBLICO | Consumo humano / Produção alimentar / Ambos |
| 11 | `ST_SERVICO_ACOMP_FAMILIAR` | flag S/N | 0,00 % | 2 | PÚBLICO | Indica se houve serviço de acompanhamento familiar |
| 12 | `NU_TECNOLOGIA_PARCERIA` | inteiro | 0,13 % | 639.256 | SENSÍVEL/AVALIAR | Nº da tecnologia no sistema do parceiro. É ID externo que permite ligação |
| 13 | `TIPO_PARCEIRO` | categórico | 0,00 % | 5 | PÚBLICO | OSC, Estado, Consórcio Público, Município, Outros |
| 14 | `NU_INSTRUMENTO` | inteiro | 0,00 % | 185 | PÚBLICO | Nº do instrumento de repasse (convênio/termo) |
| 15 | `ANO_INSTRUMENTO` | ano (4 díg.) | 0,00 % | 23 | PÚBLICO | Ano do instrumento |
| 16 | `SG_ENTIDADE_PARCEIRA` | categórico | 0,00 % | 156 | PÚBLICO | Sigla da entidade parceira (convenente) |
| 17 | `CNPJ_PARCEIRA` | texto, 14 dígitos | 0,00 % | 157 | PÚBLICO | CNPJ da entidade parceira (pessoa jurídica) |
| 18 | `NU_CONTRATO` | inteiro | 0,00 % | 287 | PÚBLICO | Nº do contrato com a executora |
| 19 | `ANO_CONTRATO` | ano (4 díg.) | 0,00 % | 25 | PÚBLICO | Ano do contrato |
| 20 | `SG_ENTIDADE_EXECUTORA` | categórico | 0,00 % | 295 | PÚBLICO | Sigla da entidade executora |
| 21 | `CNPJ_EXECUTORA` | texto, 14 dígitos | 0,00 % | 296 | PÚBLICO | CNPJ da executora (pessoa jurídica) |
| 22 | `DT_INICIO_CONSTR` | timestamp `AAAA-MM-DD hh:mm:ss.sss` | 0,00 % | 8.284 | PÚBLICO | Data de início da construção |
| 23 | `DT_FIM_CONSTR` | timestamp | 0,00 % | 8.335 | PÚBLICO | Data de conclusão da construção |
| 24 | `DT_INFO` | timestamp | 55,45 % | 4.395 | SENSÍVEL/AVALIAR | Data de informação/registro no sistema (semântica a confirmar) |
| 25 | `NO_UNIDADE_TERRITORIAL_ESPECIAL` | categórico | 99,98 % | 11 | PÚBLICO | Unidade de conservação/território especial (RESEX, FLONA…) |
| 26 | `GE_LATITUDE` | texto → decimal (ver §3) | 10,65 % | 703.690 | SENSÍVEL/AVALIAR | Latitude da tecnologia. Nas familiares, aponta o domicílio da família |
| 27 | `GE_LONGITUDE` | texto → decimal (ver §3) | 10,65 % | 591.620 | SENSÍVEL/AVALIAR | Longitude, idem |
| 28 | `DT_REGISTRO` | timestamp | 0,66 % | 7.849 | SENSÍVEL/AVALIAR | Data de registro do beneficiário (idêntica a `DT_CRIACAO` em 100 % das linhas) |
| 29 | `ID_BENEFICIARIO` | inteiro | 0,66 % | 1.346.682 | **PESSOAL** | ID interno do beneficiário |
| 30 | `NO_BENEFICIARIO` | texto livre (até 80) | 0,66 % | 1.076.825 | **PESSOAL** | Nome do(a) responsável familiar |
| 31 | `NU_CPF` | texto, 11 dígitos | 0,66 % | 1.263.904 | **PESSOAL** | CPF do(a) responsável familiar |
| 32 | `CO_FAMILIAR_FAM` | texto, 11 dígitos | 99,70 % | 4.078 | **PESSOAL** | Código familiar (CadÚnico) |
| 33 | `DT_CRIACAO` | timestamp | 0,66 % | 7.849 | SENSÍVEL/AVALIAR | Data de criação do registro do beneficiário (redundante com `DT_REGISTRO`) |
| 34 | `NU_NIS_BENEFICIARIO` | texto, 11 dígitos | 99,70 % | 4.055 | **PESSOAL** | NIS do beneficiário |
| 35 | `TP_SEXO` | F/M | 0,66 % | 2 | **PESSOAL** | Sexo do(a) responsável. Na linha é atributo pessoal; agregado por município pode ser publicado |
| 36 | `QT_PESSOA_FAMILIA` | inteiro (0–95) | 0,66 % | 82 | SENSÍVEL/AVALIAR | Nº de pessoas na família |
| 37 | `ST_TECNOLOGIA_ESCOLAR` | flag S/N | 0,00 % | 2 | PÚBLICO | Indica se a tecnologia é escolar |
| 38 | `ID_ESCOLA_BENEFICIARIA` | inteiro | 99,34 % | 8.915 | SENSÍVEL/AVALIAR | ID interno da escola |
| 39 | `CO_INEP` | texto, 8 dígitos | 99,34 % | 6.660 | PÚBLICO | Código INEP da escola (público no Censo Escolar) |
| 40 | `NO_ESCOLA` | texto | 99,34 % | 8.408 | PÚBLICO | Nome da escola |
| 41 | `ANEXO_ESCOLAR` | — | **100 %** | 0 | PÚBLICO | Sempre vazio |
| 42 | `LOGRADOURO_ESCOLA` | texto livre | 99,34 % | 822 | SENSÍVEL/AVALIAR | Endereço da escola. É institucional, mas o texto livre precisa de revisão antes de publicar |
| 43 | `DH_GERACAO` | timestamp com fuso | 0,00 % | 1 | PÚBLICO | Data/hora de geração da extração |

**Formato dos identificadores pessoais (só validação agregada):**
- `NU_CPF`: 100 % dos preenchidos têm 11 dígitos e **0 % falham no dígito verificador**. Há 81.473 CPFs em mais de uma linha, somando 164.319 linhas (12,2 % dos preenchidos). Isso é esperado quando a mesma família recebe mais de uma tecnologia, por exemplo a cisterna de consumo e depois a de produção.
- `NU_NIS_BENEFICIARIO`: 11 dígitos e 0 % com dígito verificador inválido. Só existe em 0,30 % das linhas (4.055). `CO_FAMILIAR_FAM` aparece praticamente nas mesmas linhas.
- `ID_BENEFICIARIO`: 68 IDs repetidos em mais de uma linha.
- `NO_BENEFICIARIO`: 97,6 % estão em caixa alta. 126.958 linhas (9,4 %) têm espaço no início ou no fim, 23.203 contêm dígitos e 10 não têm sobrenome.
- `TP_SEXO`: F 65,1 %, M 34,2 %, nulo 0,66 % (as linhas escolares).

### Valores mais frequentes (campos públicos)

| Campo | Top 5 (contagem) |
|---|---|
| `SG_UF` | BA 371.093 · CE 302.164 · PE 196.356 · PB 122.065 · PI 87.000 |
| `NO_MUNICIPIO` | Itapipoca 12.972 · Caruaru 6.335 · Campo Formoso 6.185 · Pedra Branca 5.971 · Quixeramobim 5.922 |
| `TIPO_COMUNIDADE` | Outros 918.091 · Sertaneja 407.381 · Quilombola 15.766 · (nulo) 8.951 · Indígena 5.512 |
| `SG_TECNOLOGIA` | Cisterna 16 mil L 1.128.882 · Cisterna Calçadão 65.948 · Cisterna Enxurrada 39.541 · Tanque de Pedra 31.452 · Barreiro Trincheira 26.699 |
| `NO_TIPO_USO` | Familiar 1.303.212 · Comunitário 52.489 |
| `NO_TIPO_FINALIDADE` | Consumo humano 1.137.614 · Produção alimentar 194.002 · Ambos 24.085 |
| `ST_SERVICO_ACOMP_FAMILIAR` | N 1.339.711 · S 15.990 |
| `TIPO_PARCEIRO` | Organização da Sociedade Civil 756.488 · Estado 474.553 · Consórcio Público 69.603 · Município 34.022 · Outros 21.035 |
| `NU_INSTRUMENTO` | 1 → 437.430 · 239 → 86.739 · 944934 → 78.065 · 2 → 74.757 · 10 → 72.457 |
| `ANO_INSTRUMENTO` | 2013 196.468 · 2012 193.255 · 2003 144.895 · 2010 144.531 · 2011 109.036 |
| `SG_ENTIDADE_PARCEIRA` | AP1MC 734.273 · CE - SDA 157.553 · BA - SEADES 140.714 · PE - SDA 84.776 · PB - SEDH 22.637 |
| `NU_CONTRATO` | 1 → 436.516 · 239 → 86.739 · 2 → 75.487 · 10 → 71.125 · 19 → 34.909 |
| `ANO_CONTRATO` | 2013 196.468 · 2012 193.255 · 2003 144.895 · 2010 144.531 · 2011 109.036 |
| `SG_ENTIDADE_EXECUTORA` | AP1MC 614.867 · CE - SDA 152.421 · BA - SEDES 133.541 · PE - SEAGRI 84.702 · BANCO DO NORDESTE 21.035 |
| `NO_UNIDADE_TERRITORIAL_ESPECIAL` | (nulo) 1.355.384 · Resex Tapajós-Arapiuns 97 · Flona de Cristópolis 86 · Flona do Araripe-Apodi 33 · Resex Arapixi 31 |
| `ST_TECNOLOGIA_ESCOLAR` | N 1.346.750 · S 8.951 |

**Linhas escolares:** são 8.951 (`ST_TECNOLOGIA_ESCOLAR = 'S'`). Nelas todos os campos do beneficiário vêm nulos. 8.915 têm escola vinculada e 36 não têm nem escola nem beneficiário. Isso explica o mesmo 0,66 % de nulos em `NO_COMUNIDADE`, `TIPO_COMUNIDADE`, `DT_REGISTRO`, `TP_SEXO` etc.

**Consistência territorial:** os 2 primeiros dígitos de `CO_IBGE` batem com `SG_UF` em 100 % das linhas, e cada `CO_IBGE` tem um único `NO_MUNICIPIO`.

## 3. Coordenadas (`GE_LATITUDE`, `GE_LONGITUDE`)

**Formato:** texto com **apóstrofo inicial** (prefixo de "forçar texto" do Excel) e **vírgula decimal**, por exemplo um valor no formato `'-9,9999999`. Não há graus/minutos/segundos, nem ponto decimal, nem valor não numérico depois de limpar. Para converter: `TRY_CAST(replace(ltrim(x, ''''), ',', '.') AS DOUBLE)`.

Base: 1.355.701 linhas.

| Métrica | Linhas | % |
|---|---:|---:|
| Coordenada nula (lat ou lon) | 144.383 | 10,65 % do total |
| Só uma das duas nula | 2 | — |
| Numéricas válidas (ambas) | 1.211.318 | 89,35 % do total |
| Zeradas (lat = 0 ou lon = 0) | 0 | 0,00 % |
| Fora do retângulo do Brasil (lat −34 a 5,3; lon −74 a −34) | 59.950 | **4,95 %** das preenchidas |
| …provavelmente invertidas (lat↔lon) | 1.801 | 0,15 % |
| …latitude com valor de longitude (lat entre −74 e −34) | 25.767 | 2,13 % |
| …longitude com valor de latitude (as duas parecem latitudes) | 14.814 | 1,22 % |
| …magnitude impossível (vírgula decimal deslocada, ex. `-385,…`) | 8.985 | 0,74 % |
| …longitude a oeste de −74 | 6.429 | 0,53 % |
| …latitude ao norte de 5,3 (sinal trocado) | 2.154 | 0,18 % |
| lat = lon (o mesmo número nos dois campos) | 5.542 | 0,46 % |
| Menos de 4 casas decimais em lat ou lon (precisão pior que ~110 m) | 54.883 | 4,53 % das preenchidas |
| Dentro do retângulo do Brasil | 1.151.368 | 84,93 % do total |
| Linhas em pontos exatamente duplicados (dentro do Brasil) | 43.506 | 3,78 % das que estão no Brasil |
| Pontos distintos repetidos / máximo de linhas no mesmo ponto | 13.713 / 594 | — |

**Casas decimais:** cerca de 70 % têm 7 casas, cerca de 27 % têm 4 ou 5 casas e 2,6 % têm 3 casas ou menos (lat). A distribuição da longitude é parecida.

**Percentis das coordenadas dentro do Brasil** (só agregados):

| Eixo | mín | p1 | p25 | mediana | p75 | p99 | máx |
|---|---:|---:|---:|---:|---:|---:|---:|
| Latitude | −34,00 | −17,15 | −11,49 | −8,52 | −6,34 | −3,15 | 5,28 |
| Longitude | −73,98 | −52,52 | −41,15 | −39,45 | −37,65 | −35,50 | −34,00 |

**Coerência com o município (heurística sem malha):** para cada `CO_IBGE`, calculei o ponto mediano das tecnologias do município e a distância de cada ponto até ele. É só um indicador e não substitui o teste ponto-em-polígono.

| Distância ao centro mediano do município | Linhas | % (de 1.151.368) |
|---|---:|---:|
| mediana / p95 / p99 | 10,3 km / 55,5 km / 123,1 km | — |
| > 50 km | 66.354 | 5,76 % |
| > 100 km | 20.253 | 1,76 % |
| > 300 km | 8.149 | 0,71 % (quase certamente erradas) |

Em municípios muito grandes (PA, AM, AP), distâncias acima de 50 km podem ser legítimas. O teste definitivo (ponto dentro do polígono do município do IBGE) **fica para depois**, quando a malha municipal do IBGE estiver em `dados/referencias/`.

**Privacidade:** nas tecnologias familiares (96 % das linhas), a coordenada é o domicílio de uma família identificável. Antes de publicar no mapa é preciso decidir a forma: agregação (grade/hexágonos/município), deslocamento aleatório (*jitter*) ou redução de precisão.

## 4. Datas

Todas no formato `AAAA-MM-DD hh:mm:ss.sss`, sem fuso. 0 valores inválidos (todos convertem para timestamp). Quase todas têm hora 00:00:00. As exceções com hora diferente de zero são: início 1.564, fim 2.237, info 44, registro 836.

| Campo | % nulos | Mín | Máx | No futuro (> 2026-12-02) | Antes de 2003 |
|---|---:|---|---|---:|---:|
| `DT_INICIO_CONSTR` | 0,00 % | 2002-04-02 | 2026-11-22 | 0 | 2 |
| `DT_FIM_CONSTR` | 0,00 % | 2003-03-25 | 2026-11-29 | 0 | 0 |
| `DT_INFO` | 55,45 % | 1989-04-04 | 2027-03-05 | 4 | 2 |
| `DT_REGISTRO` | 0,66 % | 2003-03-20 | 2026-12-02 | 0 | 0 |
| `DT_CRIACAO` | 0,66 % | 2003-03-20 | 2026-12-02 | 0 | 0 |

- Fim antes do início: **0**.
- Duração da obra (fim − início): mediana de 4 dias, p95 de 23 dias, máximo de 8.769 dias. 4.349 obras (0,32 %) aparecem com mais de 365 dias.
- Ano de fim da construção anterior a `ANO_CONTRATO`: 38.122 linhas (2,81 %). Pode ser regularização de construções antigas ou ano de contrato errado.
- `DT_REGISTRO` = `DT_CRIACAO` em 100 % das linhas preenchidas, ou seja, os campos são redundantes.

**Distribuição por ano:**

| Ano | DT_INICIO_CONSTR | DT_FIM_CONSTR | DT_INFO | DT_REGISTRO / DT_CRIACAO |
|---|---:|---:|---:|---:|
| 1989 | — | — | 1 | — |
| 1992 | — | — | 1 | — |
| 2002 | 2 | — | — | — |
| 2003 | 2.266 | 2.125 | — | 2.264 |
| 2004 | 28.684 | 27.359 | — | 28.671 |
| 2005 | 49.841 | 47.246 | — | 49.783 |
| 2006 | 76.099 | 75.223 | — | 76.023 |
| 2007 | 47.686 | 52.308 | — | 47.655 |
| 2008 | 32.951 | 32.958 | — | 32.477 |
| 2009 | 77.705 | 77.533 | — | 77.036 |
| 2010 | 46.007 | 46.272 | — | 45.208 |
| 2011 | 91.448 | 91.649 | — | 90.810 |
| 2012 | 91.434 | 89.276 | 21.771 | 108.184 |
| 2013 | 152.841 | 152.824 | 120.083 | 189.927 |
| 2014 | 160.437 | 161.750 | 73.107 | 139.386 |
| 2015 | 115.486 | 116.262 | 97.671 | 114.846 |
| 2016 | 76.768 | 76.838 | 41.825 | 62.432 |
| 2017 | 55.485 | 55.511 | 25.706 | 40.502 |
| 2018 | 37.024 | 36.914 | 32.821 | 38.631 |
| 2019 | 33.362 | 33.470 | 18.410 | 28.181 |
| 2020 | 9.641 | 9.641 | 5.689 | 6.559 |
| 2021 | 4.747 | 4.747 | 3.886 | 3.841 |
| 2022 | 6.711 | 6.711 | 7.966 | 7.943 |
| 2023 | 4.524 | 4.522 | 3.886 | 3.949 |
| 2024 | 52.300 | 51.622 | 49.546 | 53.061 |
| 2025 | 54.513 | 54.426 | 55.937 | 56.499 |
| 2026 | 47.739 | 48.514 | 45.655 | 42.882 |
| 2027 | — | — | 4 | — |

## 5. Contagem por UF

21 UFs, 1.585 municípios.

| UF | Registros | % do total | Municípios | % sem coordenada |
|---|---:|---:|---:|---:|
| BA | 371.093 | 27,37 % | 287 | 6,97 % |
| CE | 302.164 | 22,29 % | 182 | 11,92 % |
| PE | 196.356 | 14,48 % | 142 | 8,28 % |
| PB | 122.065 | 9,00 % | 202 | 15,96 % |
| PI | 87.000 | 6,42 % | 161 | 19,71 % |
| RN | 82.404 | 6,08 % | 152 | 13,23 % |
| MG | 81.293 | 6,00 % | 112 | 9,35 % |
| AL | 67.073 | 4,95 % | 53 | 11,54 % |
| SE | 26.736 | 1,97 % | 29 | 9,58 % |
| MA | 5.767 | 0,43 % | 69 | 5,24 % |
| PA | 5.734 | 0,42 % | 49 | 7,90 % |
| RS | 2.271 | 0,17 % | 78 | 1,45 % |
| AM | 2.030 | 0,15 % | 12 | 0,25 % |
| AC | 989 | 0,07 % | 12 | 0,20 % |
| AP | 849 | 0,06 % | 3 | 2,24 % |
| ES | 542 | 0,04 % | 12 | 0,18 % |
| MS | 520 | 0,04 % | 4 | 0,00 % |
| GO | 390 | 0,03 % | 18 | 0,51 % |
| SC | 147 | 0,01 % | 6 | 0,00 % |
| DF | 141 | 0,01 % | 1 | 0,00 % |
| RO | 137 | 0,01 % | 1 | 0,00 % |

## 6. Contagem por tecnologia

41 modelos. `SG_TECNOLOGIA` e `NU_MODELO_TECNOLOGIA` são 1:1, e cada modelo tem um único tipo de uso e uma única finalidade.

| Tecnologia (`SG_TECNOLOGIA`) | Modelo | Uso | Finalidade | Registros | % |
|---|---|---|---|---:|---:|
| Cisterna 16 mil L | 1 | Familiar | Consumo humano | 1.128.882 | 83,27 % |
| Cisterna Calçadão | 2 | Familiar | Produção alimentar | 65.948 | 4,86 % |
| Cisterna Enxurrada | 3 | Familiar | Produção alimentar | 39.541 | 2,92 % |
| Tanque de Pedra | 94 | Comunitário | Produção alimentar | 31.452 | 2,32 % |
| Barreiro Trincheira | 4 | Familiar | Produção alimentar | 26.699 | 1,97 % |
| Cisterna Calçadão com SAFISP | 21 | Familiar | Produção alimentar | 9.517 | 0,70 % |
| Cisterna Telhadão (25 mil, 40 m2) | 10 | Familiar | Ambos | 9.360 | 0,69 % |
| Cisterna Escolar 52 mil L | 6 | Comunitário | Ambos | 8.691 | 0,64 % |
| Barreiro Trincheira Coletivo | 92 | Comunitário | Produção alimentar | 5.962 | 0,44 % |
| Barragem Subterrânea | 5 | Familiar | Produção alimentar | 5.311 | 0,39 % |
| Cisterna Enxurrada com SAFISP | 22 | Familiar | Produção alimentar | 3.320 | 0,24 % |
| Outras implementações | 99 | Familiar | Ambos | 3.202 | 0,24 % |
| Limpeza de Aguadas | 93 | Familiar | Produção alimentar | 2.741 | 0,20 % |
| Sist. Pluvial Multiuso Autônomo | 8 | Familiar | Consumo humano | 2.663 | 0,20 % |
| Sist. Pluvial Multiuso Comunitário | 7 | Comunitário | Consumo humano | 2.202 | 0,16 % |
| Microaçude | 23 | Familiar | Produção alimentar | 2.083 | 0,15 % |
| Bomba Popular | 90 | Comunitário | Ambos | 1.670 | 0,12 % |
| Barraginha | 95 | Familiar | Produção alimentar | 1.094 | 0,08 % |
| Microssist Comunitário (man. subterrâneo) | 15 | Comunitário | Consumo humano | 967 | 0,07 % |
| Cisterna 16 mil L (ampliação Telhado 20 m2) | 31.1 | Familiar | Consumo humano | 601 | 0,04 % |
| Sist. Pluvial Multiuso Comunitário Várzea | 14 | Comunitário | Consumo humano | 516 | 0,04 % |
| Cisterna Ferrocimento 16 mil L | 9 | Familiar | Consumo humano | 489 | 0,04 % |
| Sist. Multiuso Comunitário com SAFISP | 25 | Comunitário | Ambos | 397 | 0,03 % |
| Sist. Pluvial Multiuso Comunitário Várzea com SAFISP | 27 | Comunitário | Ambos | 344 | 0,03 % |
| Sist. Multiuso (Autônomo/Várzea) | 13 | Familiar | Consumo humano | 307 | 0,02 % |
| Sist. Tratamento e Reuso | 11 | Familiar | Produção alimentar | 278 | 0,02 % |
| Cisterna Escolar 10 mil L | 12 | Comunitário | Consumo humano | 260 | 0,02 % |
| Recuperação de Cisterna - Parede | 32.2 | Familiar | Consumo humano | 251 | 0,02 % |
| Cisterna 16 mil L (ampliação Telhado 40 m2) | 31.2 | Familiar | Consumo humano | 167 | 0,01 % |
| Recuperação de Cisterna - Piso | 32.1 | Familiar | Consumo humano | 141 | 0,01 % |
| Sist. Multiuso Autônomo com SAFISP | 24 | Familiar | Ambos | 138 | 0,01 % |
| Sist. Multiuso Autônomo/Várzea com SAFISP | 26 | Familiar | Ambos | 136 | 0,01 % |
| Recuperação de Cisterna - Cobertura | 32.3 | Familiar | Consumo humano | 116 | 0,01 % |
| Cisterna Telhadão (16 mil, 80 m2) | 18 | Familiar | Ambos | 101 | 0,01 % |
| Barragem Subterrânea com SAFISP | 28 | Familiar | Produção alimentar | 55 | < 0,01 % |
| Cisterna Telhadão (25 mil, 80 m2) | 17 | Familiar | Ambos | 29 | < 0,01 % |
| Microssistema com Ponto Coletivo | 29 | Comunitário | Consumo humano | 28 | < 0,01 % |
| Sist. Multiuso (Autônomo/Simplificado) | 20 | Familiar | Consumo humano | 24 | < 0,01 % |
| Cisterna Telhadão (52 mil L) | 33 | Familiar | Ambos | 9 | < 0,01 % |
| Cisterna Telhadão (16 mil, 40 m2) | 35 | Familiar | Ambos | 8 | < 0,01 % |
| Barreiro Lonado | 91 | Familiar | Produção alimentar | 1 | < 0,01 % |

## 7. Problemas de qualidade encontrados

1. **Coordenadas em texto "à moda Excel"**: todas têm apóstrofo inicial e vírgula decimal. Precisam de limpeza antes de qualquer uso numérico.
2. **10,65 % sem coordenada** (144.383 linhas). O percentual é maior no PI (19,7 %), na PB (16,0 %), no RN (13,2 %) e no CE (11,9 %).
3. **4,95 % das coordenadas preenchidas estão fora do Brasil**. Os motivos principais são latitude preenchida com a longitude (25.767), longitude preenchida com uma latitude (14.814), vírgula deslocada/magnitude impossível (8.985), lon a oeste de −74 (6.429), sinal trocado (2.154) e lat/lon invertidas (1.801). Algumas são recuperáveis (inversão, troca de sinal), mas a maioria deve ser descartada ou geocodificada pela comunidade/município.
4. **5.542 linhas com lat = lon**: erro de digitação/cópia.
5. **4,53 % com menos de 4 casas decimais**, ou seja, precisão de cerca de 100 m a 10 km. Isso não serve para ponto exato, mas serve para agregação.
6. **Pontos duplicados**: 43.506 linhas (3,8 %) caem em 13.713 pontos repetidos, e um único ponto concentra 594 tecnologias. Provavelmente é uma coordenada padrão (sede, comunidade ou GPS não lido). Investigar antes de plotar.
7. **Possível incoerência com o município**: 5,8 % dos pontos ficam a mais de 50 km do centro mediano do município, e 0,7 % a mais de 300 km. O teste por polígono IBGE fica pendente.
8. **`DT_INFO` 55 % nula**, com 2 datas anteriores a 2003 (1989 e 1992) e 4 no futuro (2027).
9. **38.122 linhas (2,8 %) com conclusão antes do ano do contrato**, e 4.349 obras com mais de 1 ano de duração (máx. de cerca de 24 anos).
10. **`QT_PESSOA_FAMILIA = 0` em 96.649 linhas (7,1 %)**, e 235 linhas com mais de 20 pessoas (máx. 95). Valores implausíveis ou ausentes disfarçados.
11. **Nome do beneficiário**: 9,4 % com espaços nas pontas e 23.203 com dígitos. Não afeta o mapa, mas importa para deduplicação.
12. **`CO_INEP = '0'` em 1.714 escolas** (placeholder no lugar de código INEP real).
13. **`ANEXO_ESCOLAR` sempre vazio**, e `DT_REGISTRO` é cópia exata de `DT_CRIACAO`. Os dois campos podem ser descartados.
14. **36 tecnologias escolares sem escola e sem beneficiário** vinculados.
15. **1 registro com quebra de linha dentro de um campo** entre aspas. O DuckDB e o `csv` do Python leem corretamente, mas ferramentas que contam linhas físicas erram por 1.
16. **CPF repetido em 81.473 beneficiários** (164.319 linhas) e **68 `ID_BENEFICIARIO` repetidos**. Isso é provavelmente legítimo (várias tecnologias por família), mas precisa ser considerado ao contar "famílias atendidas" versus "tecnologias construídas".

Pontos sem problema: codificação (UTF-8 válido), estrutura (43 campos em todas as linhas), chave primária única, UF × código IBGE 100 % coerente, CPF/NIS com dígito verificador 100 % válido, nenhuma data inválida, nenhuma data de construção no futuro e nenhuma coordenada zerada.

## 8. Base pública (`dados/publicos/`) — gerada por `pipeline/02_gerar_publico.py`

Decisão do projeto (2026-12-02): publicar o **ponto exato** de cada tecnologia, **sem campos pessoais** e **sem corrigir coordenadas**. Os pontos com erro continuam na base e são sinalizados, para que os erros fiquem visíveis. A correção será feita em outro processo, e depois a entrada será trocada pela base corrigida (ver `pipeline/README.md`).

**Arquivos**

| Arquivo | Conteúdo |
|---|---|
| `dados/publicos/cisternas_publico.parquet` | todas as 1.355.701 linhas, inclusive as sem coordenada |
| `dados/publicos/cisternas_pontos.fgb` | FlatGeobuf (EPSG:4326) com as 1.211.318 linhas que têm coordenada numérica, inclusive as erradas |
| `site/tiles/cisternas.pmtiles` | vector tiles, camada `cisternas`, z0–14, com os atributos do popup e dos filtros. São 1.210.340 pontos, todos presentes no z14. Os 978 pontos com |lat| > 85,05 não cabem em Web Mercator e ficam só no parquet e no FGB |

**Campos removidos:** `ID_BENEFICIARIO`, `NO_BENEFICIARIO`, `NU_CPF`, `CO_FAMILIAR_FAM`, `NU_NIS_BENEFICIARIO`, `TP_SEXO` (pessoais), `ANEXO_ESCOLAR` (sempre vazio) e `DT_REGISTRO` (cópia de `DT_CRIACAO`).

**Campos publicados (51):**
- Originais (35): `CO_IBGE`, `SG_UF`, `NO_MUNICIPIO`, `NO_COMUNIDADE`, `TIPO_COMUNIDADE`, `ID_TEC_SOC_CONSTRUIDA` (inteiro), `NU_MODELO_TECNOLOGIA`, `SG_TECNOLOGIA`, `NO_TIPO_USO`, `NO_TIPO_FINALIDADE`, `ST_SERVICO_ACOMP_FAMILIAR`, `NU_TECNOLOGIA_PARCERIA`, `TIPO_PARCEIRO`, `NU_INSTRUMENTO`, `ANO_INSTRUMENTO` (inteiro), `SG_ENTIDADE_PARCEIRA`, `CNPJ_PARCEIRA`, `NU_CONTRATO`, `ANO_CONTRATO` (inteiro), `SG_ENTIDADE_EXECUTORA`, `CNPJ_EXECUTORA`, `DT_INICIO_CONSTR`, `DT_FIM_CONSTR`, `DT_INFO`, `NO_UNIDADE_TERRITORIAL_ESPECIAL`, `DT_CRIACAO`, `QT_PESSOA_FAMILIA` (inteiro), `ST_TECNOLOGIA_ESCOLAR`, `ID_ESCOLA_BENEFICIARIA`, `CO_INEP`, `NO_ESCOLA`, `LOGRADOURO_ESCOLA`, `DH_GERACAO`, `GE_LATITUDE` e `GE_LONGITUDE`. As datas são timestamps no parquet e texto `AAAA-MM-DD` no FGB e nos tiles. As coordenadas vêm em `DOUBLE`, com o valor original.
- Qualidade (16): `QUALIDADE_COORD`, `N_PROBLEMAS_COORD`, 11 colunas `FLAG_*`, mais `CO_IBGE_PONTO` (município, pela malha IBGE 2025, onde o ponto cai; nulo se não cai em nenhum), `NO_MUNICIPIO_PONTO` ("Nome - UF", preenchido só quando difere do informado) e `DIST_LIMITE_MUN_M` (distância geodésica, em metros, até o limite do município informado; nulo quando o ponto está dentro dele).

> Decisão do projeto (2026-12-02): `NO_COMUNIDADE`, `QT_PESSOA_FAMILIA`, `DT_CRIACAO` e `DT_INFO` ficam no arquivo público **e** no mapa. Em §2 esses campos estão classificados como SENSÍVEL/AVALIAR, porque junto com o ponto exato do domicílio aumentam o risco de reidentificação. Os 6 campos pessoais continuam fora de todas as saídas.

**Atributos nos tiles (19):** `ID_TEC_SOC_CONSTRUIDA`, `SG_TECNOLOGIA`, `NU_MODELO_TECNOLOGIA`, `SG_UF`, `NO_MUNICIPIO`, `CO_IBGE`, `DT_INICIO_CONSTR`, `DT_FIM_CONSTR`, `SG_ENTIDADE_PARCEIRA`, `SG_ENTIDADE_EXECUTORA`, `QUALIDADE_COORD`, `NO_COMUNIDADE`, `QT_PESSOA_FAMILIA`, `DT_CRIACAO`, `DT_INFO`, `CO_IBGE_PONTO`, `NO_MUNICIPIO_PONTO` e `DIST_LIMITE_MUN_M`, mais o calculado `CONTRATO` = `NU_CONTRATO/ANO_CONTRATO` (junto com `SG_ENTIDADE_EXECUTORA`, identifica os 627 contratos). Nos tiles, as datas são texto `AAAA-MM-DD`. Outros IDs internos (`NU_TECNOLOGIA_PARCERIA`, `ID_ESCOLA_BENEFICIARIA`) e as `FLAG_*` não vão para os tiles. A lista fica em `[tiles].atributos` de `pipeline/config.toml`.

### `QUALIDADE_COORD` e `FLAG_*`

Cada flag é booleana e independente: um ponto pode ter várias. `N_PROBLEMAS_COORD` conta quantas são verdadeiras. `QUALIDADE_COORD` é a categoria do **problema mais grave**, na ordem da tabela. Retângulo do Brasil: lat −34 a 5,3 e lon −74 a −34.

| Ordem | `QUALIDADE_COORD` | Flag | Regra | Flag verdadeira | Linhas na categoria |
|---:|---|---|---|---:|---:|
| 1 | `sem_coordenada` | `FLAG_SEM_COORDENADA` | lat ou lon nula ou não numérica | 144.383 | 144.383 |
| 2 | `lat_igual_lon` | `FLAG_LAT_IGUAL_LON` | lat = lon | 5.542 | 5.542 |
| 3 | `invertida` | `FLAG_INVERTIDA` | fora do Brasil, mas dentro com lat↔lon trocadas | 1.801 | 1.801 |
| 4 | `magnitude_impossivel` | `FLAG_MAGNITUDE_IMPOSSIVEL` | \|lat\| > 74 ou \|lon\| > 180 (vírgula deslocada) | 8.989 | 8.780 |
| 5 | `fora_brasil_lat_eh_lon` | `FLAG_LAT_EH_LON` | lat entre −74 e −34 e lon no intervalo do Brasil (as duas são longitudes) | 25.767 | 24.469 |
| 6 | `fora_brasil_duas_latitudes` | `FLAG_DUAS_LATITUDES` | lat e lon no intervalo de latitude do Brasil | 14.814 | 10.779 |
| 7 | `fora_brasil_outros` | `FLAG_FORA_BRASIL` | qualquer outro ponto fora do retângulo (lon a oeste de −74, lat ao norte de 5,3…) | 59.950 (todos os fora) | 8.579 |
| 8 | `fora_do_municipio` | `FLAG_FORA_MUNICIPIO` | dentro do Brasil, fora da poligonal IBGE do município informado (`CO_IBGE`) e a **mais de 1 km** do limite | 114.159 | 114.159 |
| 9 | `poucas_casas_decimais` | `FLAG_POUCAS_CASAS_DECIMAIS` | lat ou lon com menos de 4 casas decimais | 54.883 | 40.315 |
| 10 | `ponto_duplicado` | `FLAG_PONTO_DUPLICADO` | outra linha tem exatamente a mesma lat/lon | 45.119 | 35.835 |
| 11 | `na_divisa_municipal` | `FLAG_DIVISA_MUNICIPAL` | fora da poligonal do município informado, mas a **até 1 km** do limite (aviso leve; o ponto conta como utilizável) | 48.492 | 45.074 |
| — | `ok` | — | nenhum problema | — | 915.985 |

69.978 linhas têm mais de um problema.

**Mudança de 2026-12-02 (teste de município):** o critério antigo `longe_do_municipio_50km` (mais de 50 km do ponto mediano das tecnologias do município) foi substituído pelo **teste ponto-em-polígono** com a malha municipal oficial do IBGE 2025 (ver `docs/fontes_referencias.md`). A tolerância de borda (`[qualidade].tolerancia_divisa_m`, 1 km) existe porque os limites municipais e o GPS de campo têm imprecisão de algumas centenas de metros. **Nenhum ponto foi movido.**
- Antes: 66.275 linhas eram `longe_do_municipio_50km`.
- Agora: dos 1.151.368 pontos dentro do retângulo do Brasil, 988.717 caem no município informado. 162.651 caem fora dele: 48.492 a até 1 km do limite e 114.159 além disso. Destes, 114.159 ficam em `fora_do_municipio` e 45.074 em `na_divisa_municipal` como categoria principal (os demais têm um problema mais grave).

### Dados do site (`site/data/`), gerados por `pipeline/04_gerar_resumo.py`

- `resumo.json`: listas dos menus (21 UFs, 1.585 municípios com bbox e nomes de comunidades, 41 modelos, 156 parceiras, 627 contratos).
- `cubo.bin.gz`: 637.676 células de contagem.

Nenhum dos dois tem campo pessoal nem coordenada individual. Data de referência do filtro de tempo: `DT_FIM_CONSTR`, ou `DT_INICIO_CONSTR` se a primeira for nula.

### Áreas das comunidades (`site/data/comunidades/`), geradas por `pipeline/05_gerar_areas_comunidades.py`

São polígonos estimados que envolvem os pontos de cada comunidade (`CO_IBGE` + `NO_COMUNIDADE` normalizada), em um GeoJSON por município. **Nenhuma coordenada da base foi alterada.** A área é só uma camada desenhada por cima. Os parâmetros e o método estão em `pipeline/README.md`.

| Propriedade | Significado |
|---|---|
| `comunidade` | nome mais frequente da comunidade |
| `chave` | nome normalizado (maiúsculas, sem acento), usado para agrupar |
| `n_total` | tecnologias da comunidade (todas) |
| `n_na_area` | tecnologias dentro da área |
| `n_descartados` | tecnologias com coordenada válida, mas distantes do grupo (fora da área) |
| `n_sem_coord_ou_problema` | sem coordenada ou com problema grave de coordenada (não entram na área) |
| `area_km2` | área do polígono (km², calculada em UTM) |
| `eps_m` | raio de vizinhança usado no DBSCAN |
| `ids_descartados`, `descartados` | identificadores e posição original dos pontos descartados |

**Comunidade no site (filtro, totalizador e área):** as comunidades são agrupadas pelo nome **normalizado**: maiúsculas, sem acento e com os espaços aparados, dentro do mesmo `CO_IBGE`. É o mesmo critério das áreas. O menu mostra a grafia mais frequente. O filtro do mapa usa todas as grafias do grupo (`["in", NO_COMUNIDADE, variantes]`), sem regenerar os tiles. O cubo do totalizador indexa a comunidade pelo grupo normalizado. Na base de 2026-12-02 não há variantes de grafia dentro do mesmo município (0 grupos), então os números não mudaram. O ajuste vale para bases futuras.
