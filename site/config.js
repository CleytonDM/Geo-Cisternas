// Configuração do mapa. Edite aqui para trocar logos, imagem de satélite, cores e fontes.
// Onde estão os dados (tiles, resumo, cubo, áreas):
// - rodando localmente (servir.bat / localhost): nas pastas do próprio site (./tiles, ./data);
// - publicado no Cloudflare Pages (*.pages.dev ou domínio próprio do Pages): em /dados, no mesmo domínio,
//   servido do bucket R2 pela Pages Function functions/dados/[[caminho]].js (binding DADOS);
// - publicado no GitHub Pages (*.github.io, enquanto existir): na URL pública do bucket R2 (r2.dev).
//   Se o bucket ganhar um domínio próprio (ex.: https://dados.seudominio.org), troque DADOS_R2_PUBLICO por ele
//   e, se quiser, use-o também no Pages trocando DADOS_PAGES. Sem barra no final.
const DADOS_R2_PUBLICO = "https://pub-62b1ed846c22491780348c7ec16f5e68.r2.dev";
const DADOS_PAGES = "/dados";
const LOCAL = ["localhost", "127.0.0.1", "[::1]", ""].includes(location.hostname);
const BASE = LOCAL ? "." : location.hostname.endsWith("github.io") ? DADOS_R2_PUBLICO : DADOS_PAGES;
// Versão do resumo/cubo: troque quando o formato mudar junto com o app.js, para o navegador não
// misturar o app novo com um resumo antigo guardado em cache (e vice-versa).
const VERSAO_DADOS = "2026-12-07";

window.CONFIG = {
  // Vector tiles dos pontos (gerados por pipeline/03_gerar_tiles.py).
  tiles: `${BASE}/tiles/cisternas.pmtiles`,
  camada: "cisternas",
  // Dados de menus e totalizador (gerados por pipeline/04_gerar_resumo.py).
  resumo: `${BASE}/data/resumo.json?v=${VERSAO_DADOS}`,
  cubo: `${BASE}/data/cubo.bin.gz?v=${VERSAO_DADOS}`,
  // Áreas estimadas das comunidades, um GeoJSON por município (pipeline/05_gerar_areas_comunidades.py).
  areas: `${BASE}/data/comunidades`,
  // Unidades territoriais especiais: lista, contagens, IDs dos pontos e poligonais simplificadas
  // (pipeline/08_gerar_unidades_territoriais.py; fontes: FUNAI, CNUC/MMA e IBGE).
  unidades: {
    lista: `${BASE}/data/unidades.json?v=${VERSAO_DADOS}`,
    cubo: `${BASE}/data/unidades_cubo.bin.gz?v=${VERSAO_DADOS}`,
    ids: `${BASE}/data/unidades_ids.json?v=${VERSAO_DADOS}`,
    poligonais: `${BASE}/data/unidades`, // <id>.geojson e tipo_<t>.geojson
    cor: "#ff7a45",
    atribuicao: 'Terras Indígenas: <a href="https://www.gov.br/funai/pt-br/atuacao/terras-indigenas/geoprocessamento-e-mapas" target="_blank" rel="noopener">FUNAI</a> · ' +
      'Unidades de Conservação: <a href="https://dados.mma.gov.br/dataset/unidadesdeconservacao" target="_blank" rel="noopener">CNUC/MMA</a> · ' +
      'Territórios quilombolas: <a href="https://www.ibge.gov.br/" target="_blank" rel="noopener">IBGE (Censo 2022)</a>',
  },
  // Pontos de zoom baixo/médio com desbaste por pixel (pipeline/07_gerar_pontos_zoom_baixo.py):
  // um arquivo por zoom (0 a 8); a partir de "zoomCompleto" o mapa usa os tiles completos acima.
  pontosBaixo: { url: `${BASE}/tiles/pontos_baixo_z{z}.pmtiles`, zmax: 8 },
  zoomCompleto: 9,
  // Atribuição dos dados dos pontos (aparece no canto do mapa).
  atribuicaoDados: 'Tecnologias: <a href="https://www.gov.br/mds/" target="_blank" rel="noopener">Programa Cisternas / MDS</a> · ' +
    'Malha municipal: <a href="https://www.ibge.gov.br/" target="_blank" rel="noopener">IBGE 2025</a>',
  corArea: "#00e5ff",

  // Logomarcas (troque os arquivos ou os caminhos).
  logoBarra: "img/cisternas_colorida.svg",      // topo da barra lateral (versão principal colorida, fundo branco)
  // Centro inferior do mapa. Decisão do usuário (2026-12-02): arte oficial na versão branca, sem box,
  // com contorno cinza. Contraria o manual (p. 8, 9, 11) e está pendente de aprovação do MDS
  // (ver docs/pendencias_aprovacao_mds.md). Versão conforme o manual: "img/cisternas_colorida_box.svg".
  textoMapa: "",  // se preenchido, mostra este texto em vez da logo
  logoMapa: "img/cisternas_negativa_contorno.svg",

  // Mapa base vetorial (modo "Mapa") e fonte dos rótulos sobre o satélite.
  estiloMapa: "https://tiles.openfreemap.org/styles/liberty", // ou .../styles/bright

  // Imagem de satélite (modo padrão). ATENÇÃO: confirmar a licença antes da publicação oficial
  // (ver docs/licencas_mapas_base.md).
  satelite: {
    nome: "Esri World Imagery",
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    tamanho: 256,
    maxzoom: 19,
    atribuicao:
      'Powered by <a href="https://www.esri.com" target="_blank" rel="noopener">Esri</a> | ' +
      "Imagens: Esri, Maxar, Earthstar Geographics e GIS User Community",
  },
  // Alternativa (troque o objeto acima por este para usar):
  sateliteAlternativo: {
    nome: "EOX Sentinel-2 cloudless 2020",
    url: "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2020_3857/default/g/{z}/{y}/{x}.jpg",
    tamanho: 256,
    maxzoom: 15,
    atribuicao:
      '<a href="https://s2maps.eu" target="_blank" rel="noopener">Sentinel-2 cloudless - s2maps.eu</a> ' +
      "by EOX IT Services GmbH (dados Copernicus Sentinel 2020)",
  },

  // Limites de município/UF sob demanda (API de malhas do IBGE).
  ibge: {
    municipio:
      "https://servicodados.ibge.gov.br/api/v3/malhas/municipios/{cod}?formato=application/vnd.geo+json&qualidade=intermediaria",
    uf: "https://servicodados.ibge.gov.br/api/v3/malhas/estados/{cod}?formato=application/vnd.geo+json&qualidade=minima",
    atribuicao: "Limites: IBGE",
  },

  // Cores
  corPadrao: "#ffc928",
  // Paleta categórica usada em "cor por modelo" (na ordem dos modelos mais frequentes).
  paleta: [
    "#ffc928", "#36c5f0", "#ff6b6b", "#7bd389", "#c792ea", "#ff9f43",
    "#4dd0e1", "#f06292", "#aed581", "#9575cd", "#ffd180", "#80cbc4",
  ],
  coresQualidade: {
    ok: "#7bd389",
    sem_coordenada: "#9e9e9e",
    fora_do_municipio: "#ff9f43",
    na_divisa_municipal: "#c6e377",
    poucas_casas_decimais: "#ffd180",
    ponto_duplicado: "#36c5f0",
    fora_brasil_lat_eh_lon: "#ff4d4d",
    fora_brasil_duas_latitudes: "#ff4d4d",
    magnitude_impossivel: "#ff4d4d",
    fora_brasil_outros: "#ff4d4d",
    lat_igual_lon: "#e040fb",
    invertida: "#e040fb",
  },

  // Vista inicial: Brasil inteiro.
  limitesIniciais: [[-74.0, -33.8], [-34.7, 5.3]],
};
