# site/

Página do mapa (piloto). É uma aplicação estática feita com MapLibre GL JS e pmtiles, carregados do unpkg em versões fixas.

O site lê **somente arquivos públicos**:

| Arquivo | Gerado por | Conteúdo |
|---|---|---|
| `tiles/cisternas.pmtiles` | `pipeline/03_gerar_tiles.py` | pontos das tecnologias com os atributos do popup e dos filtros |
| `data/resumo.json` | `pipeline/04_gerar_resumo.py` | listas dos menus (UFs, municípios com bbox e comunidades, modelos, parcerias, contratos) |
| `data/cubo.bin.gz` | `pipeline/04_gerar_resumo.py` | contagens agregadas usadas pelo totalizador |
| `data/comunidades/{CO_IBGE}.geojson` | `pipeline/05_gerar_areas_comunidades.py` | área estimada de cada comunidade (carregada sob demanda) |

Nenhum desses arquivos contém nome, CPF, NIS ou endereço.

## Como abrir

O PMTiles precisa de requisições HTTP *Range*, e o `python -m http.server` não atende esse tipo de requisição. Use o servidor incluído:

- Dê dois cliques em **`servir.bat`** (na raiz do projeto). Ele abre http://localhost:8000.
- Ou rode na linha de comando:

```powershell
.venv\Scripts\python site\servir.py 8000 --abrir
```

Não abra o `index.html` direto do disco (`file://`), porque o mapa não carrega dessa forma. É preciso internet para as bibliotecas, o mapa base, o satélite e os contornos do IBGE.

## Como trocar

Tudo fica em **`config.js`**:

- **Logomarcas:** use os caminhos `logoBarra` e `logoMapa`. Os arquivos oficiais estão em `img/` (veja "Marca" abaixo).
- **Imagem de satélite:** edite o objeto `satelite` (`url`, `maxzoom`, `atribuicao`). Já existe uma alternativa pronta em `sateliteAlternativo` (EOX Sentinel-2 cloudless). Para usá-la, copie esse objeto para `satelite`. ⚠️ Antes da publicação oficial, confirme a licença (ver `docs/licencas_mapas_base.md`).
- **Mapa vetorial (modo "Mapa"):** em `estiloMapa`, troque entre `…/styles/liberty` e `…/styles/bright` (OpenFreeMap).
- **Cores:** `corPadrao`, `paleta` (cor por modelo, na ordem dos modelos mais frequentes) e `coresQualidade`.
- **Contornos de município/UF:** em `ibge`. Eles vêm da API de malhas do IBGE, buscados sob demanda.

## Funcionalidades

- Mapa em tela cheia com arrastar, zoom pela roda, botões de zoom, bússola e escala. O satélite é a camada padrão (com os rótulos do mapa por cima), e há botão para alternar para **Mapa**.
- Barra lateral recolhível pelo botão ☰. No celular, ela vira uma gaveta inferior.
  - **Topo fixo:** logo, totalizador e os filtros ativos em *chips* (o ✕ remove cada filtro).
  - **Corpo:** é a única parte com rolagem. Tem seções recolhíveis com o título na linha inteira, um chevron à direita e um resumo do filtro quando a seção está recolhida (ex.: "Tecnologia · 3 selecionadas"). O espaçamento lateral é de 22 px.
  - **Rodapé fixo:** botão "Limpar filtros", desabilitado quando não há filtro.
  - **Município:** tem campo próprio, com autocompletar, na seção Local, sincronizado com a busca do topo.
  - **Tecnologias:** a lista mostra as 8 mais frequentes e um link "mostrar todos (41)".
  - **Visão inicial:** enquadra o Brasil descontando a largura do painel e da busca, e se reajusta ao redimensionar ou ao abrir/fechar o menu, até o usuário navegar.
  - **Acessibilidade:** foco visível no teclado.
- Filtros combinados, aplicados como expressões de filtro do MapLibre:
  - período (ano, mês ou intervalo), usando a data de conclusão da construção ou, se ausente, a de início;
  - UF e município, com busca e autocompletar;
  - comunidade;
  - modelo (múltipla escolha);
  - parceria e contrato, em duas camadas. A parceria (instrumento) aparece como "Ano - UF - nº - entidade parceira", do ano mais recente para o mais antigo. O contrato só pode ser escolhido depois da parceria e aparece como "entidade executora - nº/ano"; se a parceria tem um único contrato, ele já vem selecionado. A UF é a da sede da entidade parceira, e os nomes resumidos vêm das tabelas do SIG Cisternas (ver `pipeline/README.md`).
  - **Unidades territoriais especiais**: filtro por tipo (Terra Indígena, FLONA, RESEX, RDS, comunidade quilombola) e lista das unidades do SIG, com busca. Ao escolher um tipo, os contornos das unidades aparecem no mapa e podem ser clicados. Ao escolher uma unidade, o mapa enquadra a poligonal oficial (FUNAI, CNUC/MMA ou IBGE), destaca o contorno e mostra só os pontos dentro dela; o totalizador conta os mesmos pontos. Dados gerados por `pipeline/08_gerar_unidades_territoriais.py`.
- **Exibição → "Ocultar pontos fora do município"** (ligado por padrão): esconde no mapa, no mapa de calor e na legenda de qualidade os pontos que caem fora do limite IBGE do município informado, a mais de 1 km da divisa, inclusive no mar ou fora do Brasil. Os pontos na divisa continuam visíveis. O totalizador continua contando todas as tecnologias e mostra quantas estão no mapa, quantas estão ocultas e quantas não têm coordenada.
- **Totalizador:** soma o cubo agregado conforme os filtros. Mostra o total de tecnologias e quantas delas têm coordenada utilizável no mapa.
- **Cores:** cor única, cor por modelo (com seletor de cor para cada modelo e legenda) ou cor pela qualidade da coordenada.
- **Município:** ao escolher, o mapa aproxima e mostra o contorno do IBGE. Para UF funciona igual.
- **Ficha pública:** abre ao clicar no ponto. Mostra modelo, comunidade, município/UF, coordenadas, pessoas na família, datas, parceria, entidade parceira, contrato, entidade executora e a qualidade da coordenada com uma explicação. Se várias tecnologias estiverem no mesmo ponto, as setas da ficha navegam entre elas.
- **Área da comunidade:** é a opção padrão quando um município e uma comunidade estão selecionados. O mapa desenha um contorno contínuo e arredondado em volta dos pontos da comunidade (gerado por `pipeline/05_gerar_areas_comunidades.py`) e aproxima até ele. A barra lateral mostra "Área estimada: X km², N de M tecnologias; K pontos distantes não considerados".
  - Os pontos descartados aparecem **na posição original**, em cinza com borda vermelha. O link "Mostrar pontos distantes" enquadra a área junto com eles.
  - **Nenhum ponto é movido:** a área é só uma camada desenhada por cima.
  - A cor fica em `corArea`, no `config.js`.
- **Mapa de calor:** é a alternativa à área (caixa separada); também exige comunidade selecionada.

**Escala:** do zoom 0 ao 8, o mapa usa os arquivos `tiles/pontos_baixo_z{z}.pmtiles` (gerados pelo `pipeline/07_gerar_pontos_zoom_baixo.py`), com **um ponto real por pixel** para cada combinação de UF, modelo, ano e seletor de pontos fora do município. Pontos no mesmo pixel não se distinguem, então o desenho equivale ao de todos os pontos. A partir do zoom 9, o mapa usa os tiles completos. Em zoom baixo, clicar num ponto aproxima até ele; a ficha abre a partir do zoom 9. Com filtro de município, comunidade, parceria/contrato, mês/intervalo ou cor por qualidade, o zoom baixo volta à amostra dos tiles completos. O totalizador não muda.

## Teste automático

Com o servidor rodando:

```powershell
.venv\Scripts\python testes\teste_site.py --capturas
```

O teste compara o totalizador com contagens calculadas no parquet público, testa a troca de mapa base, a ficha, o contorno, as cores e verifica se há erros no console. As capturas de tela ficam em `docs/capturas/`.

## Marca (logos oficiais)

Fontes:
- `dados/referencias/CISTERNAS_Manual_de_Marca.pdf`: manual do MDS, baixado em 2026-12-02.
- `dados/referencias/CISTERNAS_Versões_da_marca/`: versões cinza, positiva e negativa.

| Arquivo | Versão | Uso no site |
|---|---|---|
| `img/cisternas_colorida.svg` | **principal (colorida)**, extraída em vetor do manual (p. 6) por `pipeline/extrair_logo_colorida.py` | topo da barra lateral (fundo branco), **96 px de altura, centralizada** (marca ≈ 208 px; botão de fechar no canto, sem sobrepor) |
| `img/cisternas_colorida_box.svg` | principal **com box branco** | alternativa conforme o manual para o centro inferior do mapa (troque `logoMapa` por ela para seguir o manual) |
| `img/cisternas_negativa_contorno.svg` | negativa (branca) oficial, **sem box, com contorno cinza** (filtro SVG; desenho inalterado) | **em uso no centro inferior do mapa: decisão do usuário, pendente de aprovação do MDS**; 52 px de altura (marca ≈ 153 px) |
| `img/cisternas_positiva.svg`, `img/cisternas_negativa.svg`, `img/cisternas_cinza.svg` | monocromáticas, extraídas de `CISTERNAS_Versões_da_marca.pdf` | reserva (não usadas) |

O desenho, as cores e as proporções não foram alterados. Só o enquadramento foi ajustado, para incluir a área de proteção.

Regras do manual aplicadas:

- **Cores da marca (p. 4):** azul-escuro `#1B6086` (C89 M54 Y28 K12) e azul-claro `#75CAE3` (C55 M0 Y10 K0). Vêm do vetor original.
- **Área de não interferência (p. 5):** X = altura da letra **C** de "CISTERNAS". Os SVGs têm margem de X em todos os lados.
- **Redução máxima (p. 6):** a marca precisa ter pelo menos **132 px** em meio digital (3,5 cm no impresso). Na barra lateral (96 px de altura) a marca fica com cerca de 208 px; no mapa (52 px de altura), com cerca de 153 px.
- **Fundos instáveis, como fotos e satélite (p. 9):** o manual manda usar "apenas a versão com o box branco". A negativa só vale sobre fundo escuro liso (p. 8), e é proibido criar arranjos fora do manual, sombra e *outline* (p. 11). **Por decisão do usuário (2026-12-02), o centro inferior do mapa usa a arte oficial negativa, sem box, com contorno cinza.** Isso está pendente de aprovação do MDS (ver `docs/pendencias_aprovacao_mds.md`). Para seguir o manual, use `logoMapa: "img/cisternas_colorida_box.svg"`.
- **Usos indevidos (p. 11):** não aplicamos sombra, rotação, distorção, troca de cores, *outline* nem uso como marca d'água.
- **Celular:** a logo do mapa fica oculta, para não ficar abaixo do tamanho mínimo. A marca continua no topo do painel.
- **Aprovação:** o manual (p. 15) pede que as peças finalizadas sejam enviadas para aprovação da equipe de publicidade do MDS (marcas@cidadania.gov.br) **antes da publicação**.
