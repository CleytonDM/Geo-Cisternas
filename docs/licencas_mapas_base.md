# Licenças dos mapas base e fontes externas do site

> ⚠️ **Pendente antes da publicação oficial:** confirmar a licença da imagem de satélite. A configuração atual serve apenas para o **piloto**.

| Uso no site | Fonte | Situação |
|---|---|---|
| Satélite (padrão) | **Esri World Imagery** (`server.arcgisonline.com/.../World_Imagery`) | O uso público e de produção depende dos termos da Esri (ArcGIS Location Services / Esri Master Agreement). Em geral, exige conta/chave da plataforma ArcGIS e atribuição "Powered by Esri" com as fontes das imagens. **Confirmar com a Esri, ou com a área jurídica/TI do órgão, antes de publicar.** A atribuição já aparece no canto do mapa. |
| Satélite (alternativa em `config.js`) | **EOX Sentinel-2 cloudless** (s2maps.eu) | A versão 2016 é CC BY 4.0. As versões **2018 em diante, inclusive a 2020 configurada, são CC BY-NC-SA 4.0**, ou seja, uso **não comercial**. Para outros usos, a EOX vende licença. Verificar se o uso governamental se enquadra. |
| Mapa vetorial e rótulos | **OpenFreeMap** (estilos *liberty*/*bright*, dados OpenStreetMap/OpenMapTiles) | Uso gratuito, sem chave. Exige a atribuição "OpenFreeMap © OpenMapTiles Data from OpenStreetMap", que já aparece. Os dados OSM estão sob ODbL. |
| Contornos de município/UF | **API de malhas do IBGE** (`servicodados.ibge.gov.br/api/v3/malhas`) | Dados públicos. Atribuição "Limites: IBGE". |
| Bibliotecas | MapLibre GL JS 5.24.1 (BSD-3), pmtiles 4.5.0 (BSD-3), carregadas do unpkg | Para funcionar offline, ou para não depender de CDN, baixe as bibliotecas para `site/vendor/` e ajuste o `index.html`. |

Alternativas de satélite que podem ser avaliadas para a versão oficial:
- mosaicos do próprio governo (por exemplo, imagens CBERS/Amazônia-1 do INPE, ou o Brasil MAIS/Planet, se houver acordo);
- um serviço comercial contratado com licença explícita.
