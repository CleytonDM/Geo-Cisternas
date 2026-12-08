/* Mapa das tecnologias sociais — Programa Cisternas (piloto).
 * Lê somente arquivos públicos: tiles/cisternas.pmtiles, data/resumo.json e data/cubo.bin.gz.
 */
(function () {
  "use strict";
  const C = window.CONFIG;
  const $ = (id) => document.getElementById(id);
  const fmt = new Intl.NumberFormat("pt-BR");
  const CAMADA_PONTOS = "pontos";
  const REF = ["coalesce", ["get", "DT_FIM_CONSTR"], ["get", "DT_INICIO_CONSTR"]];
  const celular = () => window.matchMedia("(max-width: 768px)").matches;

  const ROTULO_QUALIDADE = {
    ok: "Sem problemas detectados",
    fora_do_municipio: "Fora do município informado",
    na_divisa_municipal: "Na divisa do município (até 1 km)",
    poucas_casas_decimais: "Poucas casas decimais",
    ponto_duplicado: "Ponto repetido",
    fora_brasil_lat_eh_lon: "Fora do Brasil (latitude com valor de longitude)",
    fora_brasil_duas_latitudes: "Fora do Brasil (duas latitudes)",
    magnitude_impossivel: "Valor impossível",
    fora_brasil_outros: "Fora do Brasil",
    lat_igual_lon: "Latitude igual à longitude",
    invertida: "Latitude e longitude trocadas",
    sem_coordenada: "Sem coordenada",
  };
  const EXPLICA_QUALIDADE = {
    ok: "Nenhum problema foi detectado na coordenada desta tecnologia.",
    fora_do_municipio:
      "O ponto não cai dentro do limite oficial (IBGE) do município informado. Pode ter sido registrado no município errado ou com coordenada imprecisa.",
    na_divisa_municipal:
      "O ponto fica fora do limite oficial do município informado, mas a menos de 1 km dele. Os limites municipais e o GPS de campo têm imprecisão de algumas centenas de metros; o ponto é considerado utilizável.",
    poucas_casas_decimais:
      "A coordenada tem menos de 4 casas decimais, o que equivale a uma precisão de centenas de metros ou mais. A posição é aproximada.",
    ponto_duplicado:
      "Outras tecnologias foram registradas exatamente na mesma coordenada. Pode ser um ponto genérico (sede, centro da comunidade) em vez da localização real.",
    fora_brasil_lat_eh_lon:
      "O ponto cai fora do Brasil: a latitude parece ter recebido o valor da longitude.",
    fora_brasil_duas_latitudes:
      "O ponto cai fora do Brasil: a longitude parece ter recebido um valor de latitude.",
    magnitude_impossivel:
      "O valor da coordenada é impossível para o Brasil — provavelmente a vírgula decimal está na posição errada.",
    fora_brasil_outros: "O ponto está fora do território brasileiro.",
    lat_igual_lon: "Latitude e longitude têm o mesmo valor — provável erro de digitação ou de cópia.",
    invertida: "Latitude e longitude parecem ter sido trocadas entre si.",
    sem_coordenada: "Esta tecnologia não tem coordenada registrada.",
  };

  // ------------------------------------------------------------------ estado
  const st = {
    uf: null, mun: null, munIdx: -1, com: null, modelos: new Set(),
    parceria: null, contrato: null, utTipo: null, ut: null, tempo: "todos", ano: null, mes: null, de: null, ate: null,
    cor: "unica", base: "satelite", calor: false, area: true, ocultarFora: true,
  };
  let resumo, cubo, map, coresModelo = {}, baseLayers = [], fichaLista = [], fichaPos = 0;
  let idxUf = {}, munPorCod = {}, munUfIdx;
  const cacheAreas = new Map();
  let areaAtual = null;
  // Unidades territoriais especiais (carregadas à parte; o site funciona sem elas).
  let UT = null, cuboUt = null, idsUt = null, utDoPonto = null;
  const cacheUt = new Map();

  function aviso(txt, ms) {
    const a = $("aviso");
    if (!txt) { a.hidden = true; return; }
    a.textContent = txt; a.hidden = false;
    if (ms) setTimeout(() => { if (a.textContent === txt) a.hidden = true; }, ms);
  }

  // ------------------------------------------------------------------ datas
  const DIA0 = Date.UTC(2000, 0, 1);
  const paraDia = (iso) => {
    const [y, m, d] = iso.split("-").map(Number);
    return Math.round((Date.UTC(y, m - 1, d) - DIA0) / 864e5);
  };
  const deDia = (n) => new Date(DIA0 + n * 864e5).toISOString().slice(0, 10);
  const fimDoMes = (y, m) => new Date(Date.UTC(y, m, 0)).toISOString().slice(0, 10);
  const dataBR = (iso) => (iso ? iso.slice(0, 10).split("-").reverse().join("/") : "—");

  function intervaloTempo() {
    if (st.tempo === "ano" && st.ano) return [`${st.ano}-01-01`, `${st.ano}-12-31`];
    if (st.tempo === "mes" && st.mes) {
      const [y, m] = st.mes.split("-").map(Number);
      return [`${st.mes}-01`, fimDoMes(y, m)];
    }
    if (st.tempo === "intervalo") return [st.de || null, st.ate || null];
    return [null, null];
  }

  // ------------------------------------------------------------------ dados
  async function carregarCubo(url = C.cubo, desc = resumo.cubo) {
    const buf = new Uint8Array(await (await fetch(url)).arrayBuffer());
    let dados = buf.buffer;
    if (buf[0] === 0x1f && buf[1] === 0x8b) {
      const ds = new Blob([buf]).stream().pipeThrough(new DecompressionStream("gzip"));
      dados = await new Response(ds).arrayBuffer();
    }
    const n = desc.linhas, cols = {};
    let off = 0;
    for (const [nome, tipo] of desc.colunas) {
      const T = tipo === "u2" ? Uint16Array : Uint8Array;
      cols[nome] = new T(dados, off, n);
      off += n * T.BYTES_PER_ELEMENT;
    }
    return cols;
  }

  // Alvo no cubo das unidades: a unidade escolhida ou "todas do tipo" (sem contar duas vezes). -1 = sem filtro.
  function alvoUt() {
    if (!UT) return -1;
    if (st.ut != null) return st.ut;
    if (st.utTipo != null) return UT.tipos.find((t) => t.cod === st.utTipo).ut;
    return -1;
  }
  function contar() {
    const utAlvo = alvoUt();
    const cb = utAlvo >= 0 ? cuboUt : cubo;
    const { mun, contrato, dia, com, n, modelo, parceria, mapa } = cb;
    const ut = cb.ut;
    const N = n.length;
    const ufAlvo = st.uf ? idxUf[st.uf] : -1;
    const munAlvo = st.munIdx;
    let comAlvo = -1;
    if (st.com && munAlvo >= 0) comAlvo = idxComunidade(resumo.municipios[munAlvo], st.com) + 1;
    const mascara = new Uint8Array(resumo.modelos.length);
    resumo.modelos.forEach((m, i) => { mascara[i] = st.modelos.has(m.cod) ? 1 : 0; });
    const parAlvo = st.parceria == null ? -1 : st.parceria;
    const conAlvo = st.contrato == null ? -1 : st.contrato;
    const [a, b] = intervaloTempo();
    const d0 = a ? paraDia(a) : -1, d1 = b ? paraDia(b) : 1e9;
    let total = 0, noMapa = 0, ocultos = 0;
    for (let i = 0; i < N; i++) {
      if (utAlvo >= 0 && ut[i] !== utAlvo) continue;
      if (munAlvo >= 0 ? mun[i] !== munAlvo : (ufAlvo >= 0 && munUfIdx[mun[i]] !== ufAlvo)) continue;
      if (comAlvo >= 0 && com[i] !== comAlvo) continue;
      if (!mascara[modelo[i]]) continue;
      if (parAlvo >= 0 && parceria[i] !== parAlvo) continue;
      if (conAlvo >= 0 && contrato[i] !== conAlvo) continue;
      if (dia[i] < d0 || dia[i] > d1) continue;
      total += n[i];
      if (mapa[i] === 1 || (mapa[i] === 2 && !st.ocultarFora)) noMapa += n[i];
      else if (mapa[i] === 2) ocultos += n[i];
    }
    return { total, noMapa, ocultos };
  }

  // Retângulo dos pontos da parceria/contrato escolhidos (com UF, modelos e período em vigor): união
  // dos retângulos dos municípios onde eles estão. O bbox do município já descarta coordenadas ruins
  // (04_gerar_resumo.py), então um ponto perdido não puxa o enquadramento para longe.
  function limitesDaParceria() {
    const { mun, contrato, dia, n, modelo, parceria, mapa } = cubo;
    const ufAlvo = st.uf ? idxUf[st.uf] : -1;
    const mascara = new Uint8Array(resumo.modelos.length);
    resumo.modelos.forEach((m, i) => { mascara[i] = st.modelos.has(m.cod) ? 1 : 0; });
    const [a, b] = intervaloTempo();
    const d0 = a ? paraDia(a) : -1, d1 = b ? paraDia(b) : 1e9;
    const vistos = new Uint8Array(resumo.municipios.length);
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (let i = 0; i < n.length; i++) {
      if (parceria[i] !== st.parceria) continue;
      if (st.contrato != null && contrato[i] !== st.contrato) continue;
      if (vistos[mun[i]] || mapa[i] === 0 || !mascara[modelo[i]]) continue;
      if (ufAlvo >= 0 && munUfIdx[mun[i]] !== ufAlvo) continue;
      if (dia[i] < d0 || dia[i] > d1) continue;
      vistos[mun[i]] = 1;
      const bb = resumo.municipios[mun[i]].bbox;
      if (!bb) continue;
      x0 = Math.min(x0, bb[0]); y0 = Math.min(y0, bb[1]); x1 = Math.max(x1, bb[2]); y1 = Math.max(y1, bb[3]);
    }
    return x0 === Infinity ? null : [x0, y0, x1, y1];
  }
  // Ao escolher parceria ou contrato, enquadra os pontos dela. Com município ou unidade escolhidos,
  // o mapa já está no lugar certo e não se move. Ao limpar a parceria, volta à UF ou ao Brasil.
  function enquadrarParceria() {
    if (st.mun || st.ut != null) return;
    if (st.parceria != null) { enquadrar(limitesDaParceria()); return; }
    if (st.uf) enquadrar(resumo.ufs.find((x) => x.sigla === st.uf).bbox);
    else enquadrar(C.limitesIniciais);
  }

  // ------------------------------------------------------------------ filtro do mapa
  function exprFiltro() {
    const f = ["all"];
    if (st.uf) f.push(["==", ["get", "SG_UF"], st.uf]);
    if (st.mun) f.push(["==", ["get", "CO_IBGE"], st.mun]);
    if (st.com && st.munIdx >= 0) {
      // Todas as grafias do mesmo nome normalizado (igual à área e ao totalizador).
      const item = resumo.municipios[st.munIdx].comunidades[idxComunidade(resumo.municipios[st.munIdx], st.com)];
      f.push(["in", ["get", "NO_COMUNIDADE"], ["literal", comVariantes(item)]]);
    }
    if (st.modelos.size < resumo.modelos.length)
      f.push(["in", ["get", "NU_MODELO_TECNOLOGIA"], ["literal", [...st.modelos]]]);
    if (st.parceria != null) {
      // Parceria = instrumento. Nos tiles, contrato = CONTRATO + SG_ENTIDADE_EXECUTORA (+ sigla da parceira).
      const p = resumo.parcerias[st.parceria];
      f.push(["==", ["get", "SG_ENTIDADE_PARCEIRA"], p.parceira]);
      const cs = st.contrato != null ? [st.contrato] : p.contratos;
      if (st.contrato != null || resumo.parcerias.some((o) => o !== p && o.parceira === p.parceira))
        f.push(["in", ["concat", ["get", "CONTRATO"], "|", ["get", "SG_ENTIDADE_EXECUTORA"]],
          ["literal", cs.map((i) => `${resumo.contratos[i].contrato}|${resumo.contratos[i].executora}`)]]);
    }
    const [a, b] = intervaloTempo();
    if (a) f.push([">=", REF, a]);
    if (b) f.push(["<=", REF, b]);
    const ua = alvoUt();
    if (ua >= 0) {
      const ids = idsUt[ua] || [];
      f.push(ids.length ? ["match", ["get", "ID_TEC_SOC_CONSTRUIDA"], ids, true, false] : ["==", 1, 0]);
    }
    if (st.ocultarFora) f.push(EXPR_NO_MUNICIPIO);
    return f;
  }
  // Ponto dentro do município informado ou a até a tolerância (na divisa). Fora do Brasil/mar: CO_IBGE_PONTO nulo.
  const TOL_DIVISA = 1000;
  const EXPR_NO_MUNICIPIO = ["any",
    ["==", ["get", "CO_IBGE_PONTO"], ["get", "CO_IBGE"]],
    ["<=", ["to-number", ["coalesce", ["get", "DIST_LIMITE_MUN_M"], 1e12]], TOL_DIVISA]];

  function exprCor() {
    if (st.cor === "modelo") {
      const m = ["match", ["get", "NU_MODELO_TECNOLOGIA"]];
      resumo.modelos.forEach((x) => m.push(x.cod, coresModelo[x.cod]));
      m.push("#cccccc");
      return m;
    }
    if (st.cor === "qualidade") {
      const m = ["match", ["get", "QUALIDADE_COORD"]];
      Object.entries(C.coresQualidade).forEach(([k, v]) => m.push(k, v));
      m.push("#cccccc");
      return m;
    }
    return C.corPadrao;
  }

  function atualizar() {
    if (!resumo || !cubo) return;
    if (map && map.getLayer(CAMADA_PONTOS)) {
      const f = exprFiltro();
      map.setFilter(CAMADA_PONTOS, f);
      map.setFilter("calor", f);
      map.setPaintProperty(CAMADA_PONTOS, "circle-color", exprCor());
      if (map.getLayer("pontos-amostra")) {
        map.setFilter("pontos-amostra", f);
        map.setPaintProperty("pontos-amostra", "circle-color", exprCor());
      }
      const calor = st.calor && st.mun && st.com;
      map.setLayoutProperty("calor", "visibility", calor ? "visible" : "none");
      aplicarEscala();
    }
    if (cubo) {
      const { total, noMapa, ocultos } = contar();
      $("total-num").textContent = fmt.format(total);
      const sem = total - noMapa - ocultos;
      $("total-det").textContent = `${fmt.format(noMapa)} no mapa`
        + (ocultos ? ` · ${fmt.format(ocultos)} ocultos (fora do município)` : "")
        + (sem ? ` · ${fmt.format(sem)} sem coordenada` : "");
    }
    legenda();
    resumoFiltros();
  }

  // ------------------------------------------------------------------ filtros ativos (chips, resumos, limpar)
  const MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
  function textoPeriodo() {
    if (st.tempo === "ano" && st.ano) return String(st.ano);
    if (st.tempo === "mes" && st.mes) { const [y, m] = st.mes.split("-"); return `${MES[+m - 1]}/${y}`; }
    if (st.tempo === "intervalo" && (st.de || st.ate)) return `${st.de ? dataBR(st.de) : "…"} – ${st.ate ? dataBR(st.ate) : "…"}`;
    return "";
  }
  const disparar = (id) => $(id).dispatchEvent(new Event("change"));
  function filtrosAtivos() {
    const f = [];
    const per = textoPeriodo();
    if (per) f.push({ sec: "periodo", txt: `Período: ${per}`, limpar: () => document.querySelector('input[name="tempo"][value="todos"]').click() });
    if (st.uf && !st.mun) f.push({ sec: "local", txt: `UF: ${st.uf}`, limpar: () => { $("f-uf").value = ""; disparar("f-uf"); } });
    if (st.mun) f.push({ sec: "local", txt: `${resumo.municipios[st.munIdx].nome} — ${st.uf}`, limpar: () => limparMunicipio() });
    if (st.com) f.push({ sec: "local", txt: `Comunidade: ${st.com}`, limpar: () => { $("f-comunidade").value = ""; selecionarComunidade(""); } });
    const nm = st.modelos.size, tot = resumo.modelos.length;
    if (nm < tot) {
      const um = resumo.modelos.find((m) => st.modelos.has(m.cod));
      f.push({ sec: "tecnologia", txt: nm === 1 ? um.nome : `${nm} de ${tot} modelos`, limpar: () => $("mod-todos").click() });
    }
    if (st.ut != null) f.push({ sec: "unidades", txt: UT.unidades[st.ut].nome, limpar: () => limparUnidade() });
    else if (st.utTipo != null) f.push({ sec: "unidades", txt: `Tipo: ${nomeTipoUt(st.utTipo)}`, limpar: () => { $("f-ut-tipo").value = ""; disparar("f-ut-tipo"); } });
    if (st.parceria != null) f.push({ sec: "parceria", txt: `Parceria: ${resumo.parcerias[st.parceria].rotulo}`, limpar: () => { $("f-parceria").value = ""; disparar("f-parceria"); } });
    if (st.contrato != null)
      f.push({ sec: "parceria", txt: `Contrato: ${resumo.contratos[st.contrato].rotulo}`, limpar: () => { $("f-contrato").value = ""; disparar("f-contrato"); } });
    return f;
  }
  function resumoFiltros() {
    const f = filtrosAtivos();
    const chips = $("chips");
    chips.innerHTML = "";
    f.forEach((x) => {
      const c = document.createElement("span"); c.className = "chip";
      const t = document.createElement("span"); t.textContent = x.txt; t.title = x.txt;
      const b = document.createElement("button"); b.type = "button"; b.textContent = "✕";
      b.setAttribute("aria-label", `Remover filtro: ${x.txt}`);
      b.addEventListener("click", x.limpar);
      c.append(t, b); chips.append(c);
    });
    chips.hidden = !f.length;
    $("btn-limpar").disabled = !f.length;
    $("res-periodo").textContent = textoPeriodo();
    $("res-local").textContent = st.mun ? resumo.municipios[st.munIdx].nome + (st.com ? " · 1 comunidade" : "") : (st.uf || "");
    const nm = st.modelos.size, tot = resumo.modelos.length;
    $("res-tecnologia").textContent = nm < tot ? `${nm} selecionada${nm === 1 ? "" : "s"}` : "";
    $("res-parceria").textContent = st.parceria == null ? ""
      : [resumo.parcerias[st.parceria].rotulo, st.contrato != null ? resumo.contratos[st.contrato].rotulo : ""].filter(Boolean).join(" · ");
    $("res-unidades").textContent = st.ut != null ? UT.unidades[st.ut].nome : st.utTipo != null ? nomeTipoUt(st.utTipo) : "";
    $("res-exibicao").textContent = st.ocultarFora ? "" : "mostrando fora do município";
    $("res-cores").textContent = st.cor === "modelo" ? "por modelo" : st.cor === "qualidade" ? "por qualidade" : "";
  }

  // ------------------------------------------------------------------ pontos por escala
  // Raio e opacidade pelo zoom: pontos pequenos e um pouco transparentes em zoom baixo, para que a
  // sobreposição mostre a concentração; contorno fino escuro só em zoom alto.
  const RAIO = ["interpolate", ["linear"], ["zoom"], 3, 1, 6, 1.5, 10, 3, 14, 5, 18, 8];
  const OPAC = ["interpolate", ["linear"], ["zoom"], 3, 0.6, 7, 0.75, 10, 0.92];
  const CONTORNO = ["interpolate", ["linear"], ["zoom"], 9, 0, 11, 0.6, 14, 1, 16, 1.2];
  const camadasBaixo = () => (C.pontosBaixo ? [...Array(C.pontosBaixo.zmax + 1).keys()].map((z) => `pb-z${z}`) : []);

  // Os pontos de zoom baixo só conhecem UF, modelo, ano, contrato (e daí a parceria) e o seletor. Com outros filtros (ou cor
  // por qualidade), o mapa usa os tiles completos em todos os zooms (amostrados em zoom baixo).
  function baixoAplicavel() {
    return !!C.pontosBaixo && !st.mun && !st.com && alvoUt() < 0
      && (st.tempo === "todos" || st.tempo === "ano") && st.cor !== "qualidade";
  }
  function filtroBaixo() {
    const f = ["all"];
    if (st.uf) f.push(["==", ["get", "UF"], st.uf]);
    if (st.modelos.size < resumo.modelos.length) f.push(["in", ["get", "MOD"], ["literal", [...st.modelos]]]);
    if (st.tempo === "ano" && st.ano) f.push(["==", ["get", "ANO"], Number(st.ano)]);
    // CT = índice do contrato no resumo (07_gerar_pontos_zoom_baixo.py)
    if (st.parceria != null)
      f.push(["in", ["get", "CT"], ["literal", st.contrato != null ? [st.contrato] : resumo.parcerias[st.parceria].contratos]]);
    if (st.ocultarFora) f.push(["==", ["get", "VIS"], 1]);
    return f;
  }
  function corBaixo() {
    if (st.cor !== "modelo") return C.corPadrao;
    const m = ["match", ["get", "MOD"]];
    resumo.modelos.forEach((x) => m.push(x.cod, coresModelo[x.cod]));
    m.push("#cccccc");
    return m;
  }
  function aplicarEscala() {
    if (!map.getLayer(CAMADA_PONTOS)) return;
    const baixo = baixoAplicavel();
    for (const id of camadasBaixo()) {
      if (!map.getLayer(id)) continue;
      map.setLayoutProperty(id, "visibility", baixo ? "visible" : "none");
      map.setFilter(id, filtroBaixo());
      map.setPaintProperty(id, "circle-color", corBaixo());
    }
    if (map.getLayer("pontos-amostra")) map.setLayoutProperty("pontos-amostra", "visibility", baixo ? "none" : "visible");
  }

  // ------------------------------------------------------------------ cores e legenda
  function iniciarCores() {
    resumo.modelos.forEach((m, i) => {
      coresModelo[m.cod] = i < C.paleta.length ? C.paleta[i]
        : `hsl(${Math.round((i * 137.508) % 360)}, 70%, ${i % 2 ? 62 : 48}%)`;
    });
  }
  const hex = (cor) => {
    if (cor.startsWith("#")) return cor;
    const c = document.createElement("canvas").getContext("2d");
    c.fillStyle = cor; return c.fillStyle;
  };

  function legenda() {
    const el = $("legenda");
    if (st.cor === "unica") { el.hidden = true; return; }
    el.hidden = false; el.innerHTML = "";
    if (st.cor === "modelo") {
      resumo.modelos.filter((m) => st.modelos.has(m.cod)).forEach((m) => {
        const d = document.createElement("div");
        const inp = document.createElement("input");
        inp.type = "color"; inp.value = hex(coresModelo[m.cod]); inp.title = "Escolher cor";
        inp.setAttribute("aria-label", `Cor de ${m.nome}`);
        inp.addEventListener("input", () => {
          coresModelo[m.cod] = inp.value;
          map.setPaintProperty(CAMADA_PONTOS, "circle-color", exprCor());
          if (map.getLayer("pontos-amostra")) map.setPaintProperty("pontos-amostra", "circle-color", exprCor());
          const bola = document.querySelector(`.lista-check [data-cod="${CSS.escape(m.cod)}"] .bola`);
          if (bola) bola.style.background = inp.value;
        });
        const s = document.createElement("span"); s.textContent = m.nome;
        d.append(inp, s); el.append(d);
      });
    } else {
      Object.entries(C.coresQualidade).forEach(([k, v]) => {
        if (k === "sem_coordenada") return;
        if (st.ocultarFora && OCULTAS_PELO_SELETOR.has(k)) return;
        const d = document.createElement("div");
        d.innerHTML = `<span class="bola" style="background:${v}"></span><span></span>`;
        d.lastChild.textContent = ROTULO_QUALIDADE[k];
        el.append(d);
      });
      if (st.ocultarFora) {
        const n = document.createElement("span"); n.className = "aviso-legenda";
        n.textContent = "Pontos fora do município (e fora do Brasil) estão ocultos. Desligue em Exibição para vê-los.";
        el.append(n);
      }
    }
  }

  // Categorias que, com o seletor ligado, não aparecem no mapa.
  const OCULTAS_PELO_SELETOR = new Set(["fora_do_municipio", "fora_brasil_lat_eh_lon", "fora_brasil_duas_latitudes",
    "fora_brasil_outros", "magnitude_impossivel", "invertida", "lat_igual_lon"]);

  // ------------------------------------------------------------------ mapa base
  function aplicarBase() {
    if (!map.getLayer("satelite")) return;
    const sat = st.base === "satelite";
    map.setLayoutProperty("satelite", "visibility", sat ? "visible" : "none");
    for (const l of baseLayers) {
      const manter = l.id.startsWith("label_") || l.id.includes("boundary");
      map.setLayoutProperty(l.id, "visibility", !sat || manter ? l.vis : "none");
    }
    document.querySelectorAll("#base button").forEach((b) => b.classList.toggle("ativo", b.dataset.base === st.base));
    map.setPaintProperty("limite-linha", "line-color", sat ? "#ffffff" : "#4a5560");
  }

  // ------------------------------------------------------------------ limites IBGE
  async function mostrarLimite(tipo, cod) {
    if (!map.getSource("limite")) await new Promise((r) => map.once("load", r)); // mapa ainda carregando
    const src = map.getSource("limite");
    if (!tipo) { src.setData({ type: "FeatureCollection", features: [] }); return; }
    const url = C.ibge[tipo].replace("{cod}", cod);
    let gj = null;
    for (const u of [url, url.replace("qualidade=intermediaria", "qualidade=minima")]) {
      try {
        const r = await fetch(u);
        if (r.ok) { gj = await r.json(); break; }
      } catch (e) { /* tenta a próxima */ }
    }
    if (!gj) { aviso("Não foi possível carregar o contorno do IBGE.", 4000); return; }
    if ((tipo === "municipio" && st.mun !== cod) || (tipo === "uf" && (st.mun || st.ut != null || idxUfCod(st.uf) !== cod))) return;
    src.setData(gj);
    return gj;
  }
  const idxUfCod = (sigla) => (resumo.ufs.find((u) => u.sigla === sigla) || {}).cod;

  function limitesDeGeojson(gj) {
    let x0 = 180, y0 = 90, x1 = -180, y1 = -90;
    const visita = (c) => {
      if (typeof c[0] === "number") { x0 = Math.min(x0, c[0]); x1 = Math.max(x1, c[0]); y0 = Math.min(y0, c[1]); y1 = Math.max(y1, c[1]); }
      else c.forEach(visita);
    };
    (gj.features || [gj]).forEach((f) => visita((f.geometry || f).coordinates));
    return x0 <= x1 ? [[x0, y0], [x1, y1]] : null;
  }

  // Margens do mapa que descontam o painel lateral aberto, a busca no topo e a ficha.
  function margens() {
    const aberto = !document.body.classList.contains("painel-fechado");
    const esq = !celular() && aberto ? $("painel").offsetWidth : 0;
    const dir = !celular() && !$("ficha").hidden ? $("ficha").offsetWidth + 12 : 0;
    const baixo = celular() && aberto ? $("painel").offsetHeight : 0;
    const p = { top: 76, bottom: 56 + baixo, left: esq + 30, right: dir + 30 };
    const W = map.getContainer().clientWidth, H = map.getContainer().clientHeight;
    if (p.left + p.right > W - 80) { p.left = Math.min(p.left, W / 2); p.right = 10; }
    if (p.top + p.bottom > H - 80) { p.top = 10; p.bottom = Math.min(p.bottom, H / 2); }
    return p;
  }
  let vistaInicial = true; // enquanto o usuário não navegar, mantém o Brasil enquadrado
  function enquadrar(bbox, instantaneo) {
    if (!bbox) return;
    const b = Array.isArray(bbox[0]) ? bbox : [[bbox[0], bbox[1]], [bbox[2], bbox[3]]];
    vistaInicial = bbox === C.limitesIniciais;
    map.fitBounds(b, { padding: margens(), maxZoom: 15, duration: instantaneo ? 0 : 900 });
  }
  function reenquadrarInicial() { if (vistaInicial && map) enquadrar(C.limitesIniciais, true); }

  // ------------------------------------------------------------------ seleção de lugar
  function selecionarMunicipio(i) {
    const m = resumo.municipios[i];
    st.mun = m.cod; st.munIdx = i; st.uf = m.uf; st.com = null; st.calor = false;
    if (st.ut != null) limparUnidade(true);
    if (map.getLayer("selecao")) fecharFicha();
    $("f-uf").value = m.uf;
    $("busca-municipio").value = $("f-municipio").value = `${m.nome} — ${m.uf}`;
    const inp = $("f-comunidade");
    inp.disabled = false; inp.value = ""; inp.placeholder = `${fmt.format(m.comunidades.length)} comunidades — digite para buscar`;
    $("lista-comunidades").innerHTML = "";
    const frag = document.createDocumentFragment();
    m.comunidades.forEach((c) => { const o = document.createElement("option"); o.value = comNome(c); frag.append(o); });
    $("lista-comunidades").append(frag);
    $("f-calor").checked = false; $("f-calor").disabled = true;
    limparArea();
    preencherContratos();
    enquadrar(m.bbox);
    mostrarLimite("municipio", m.cod).then((gj) => { if (gj && st.mun === m.cod) enquadrar(limitesDeGeojson(gj)); });
    atualizar();
  }

  function limparMunicipio(semEnquadrar) {
    st.mun = null; st.munIdx = -1; st.com = null; st.calor = false;
    $("busca-municipio").value = $("f-municipio").value = "";
    const inp = $("f-comunidade");
    inp.value = ""; inp.disabled = true; inp.placeholder = "Selecione um município antes";
    $("lista-comunidades").innerHTML = "";
    $("f-calor").checked = false; $("f-calor").disabled = true;
    limparArea();
    if (st.uf) {
      const u = resumo.ufs.find((x) => x.sigla === st.uf);
      if (!semEnquadrar) enquadrar(u.bbox);
      mostrarLimite("uf", u.cod);
    } else {
      mostrarLimite(null);
      if (!semEnquadrar) enquadrar(C.limitesIniciais);
    }
    atualizar();
  }

  function selecionarComunidade(nome) {
    if (nome && nome === st.com) return; // evita reprocessar (ex.: "change" disparado no blur)
    const m = resumo.municipios[st.munIdx];
    st.com = m && idxComunidade(m, nome) >= 0 ? nome : null;
    $("f-calor").disabled = !st.com;
    $("f-area").disabled = !st.com;
    if (!st.com) { st.calor = false; $("f-calor").checked = false; }
    areaAtual = null;
    atualizar();
    if (st.com) mostrarArea(true);
  }

  // ------------------------------------------------------------------ área da comunidade
  const chaveComunidade = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/\s+/g, " ").trim().toUpperCase();

  // Itens de comunidade no resumo: "nome" | [nome, variantes] | [nome, variantes, chave]
  const comNome = (c) => (typeof c === "string" ? c : c[0]);
  const comVariantes = (c) => (typeof c === "string" ? [c] : c[1]);
  const comChave = (c) => (typeof c !== "string" && c[2]) || chaveComunidade(comNome(c));
  function idxComunidade(m, nome) {
    if (!m._idx) { m._idx = new Map(); m.comunidades.forEach((c, i) => m._idx.set(comNome(c), i)); }
    const i = m._idx.get(nome);
    return i === undefined ? -1 : i;
  }

  function limparArea() {
    areaAtual = null;
    if (map && map.getSource("area")) {
      map.getSource("area").setData({ type: "FeatureCollection", features: [] });
      map.getSource("area-desc").setData({ type: "FeatureCollection", features: [] });
    }
    $("area-info").hidden = true;
    $("f-area").disabled = true;
  }

  async function mostrarArea(enquadrarArea) {
    const cod = st.mun, com = st.com;
    if (!cod || !com) { limparArea(); return; }
    let gj = cacheAreas.get(cod);
    if (!gj) {
      try {
        const r = await fetch(`${C.areas}/${cod}.geojson`);
        gj = r.ok ? await r.json() : { features: [] };
      } catch (e) { gj = { features: [] }; }
      cacheAreas.set(cod, gj);
    }
    if (st.mun !== cod || st.com !== com) return;
    const chave = comChave(resumo.municipios[st.munIdx].comunidades[idxComunidade(resumo.municipios[st.munIdx], com)]);
    areaAtual = gj.features.find((f) => f.properties.chave === chave) || null;
    const info = $("area-info");
    info.hidden = false;
    if (!areaAtual) {
      info.textContent = "Sem área estimada: a comunidade não tem pontos com coordenada utilizável.";
      map.getSource("area").setData({ type: "FeatureCollection", features: [] });
      atualizar();
      if (enquadrarArea) enquadrarPontosComunidade();
      return;
    }
    const p = areaAtual.properties;
    const km2 = p.area_km2.toLocaleString("pt-BR", { maximumFractionDigits: p.area_km2 < 10 ? 2 : 1 });
    info.innerHTML = "";
    const l1 = document.createElement("b"); l1.textContent = `Área estimada: ${km2} km²`;
    const l2 = document.createElement("div");
    l2.textContent = `${fmt.format(p.n_na_area)} de ${fmt.format(p.n_total)} tecnologias na área`
      + (p.n_descartados ? ` · ${fmt.format(p.n_descartados)} ponto(s) distante(s) não considerado(s)` : "")
      + (p.n_sem_coord_ou_problema ? ` · ${fmt.format(p.n_sem_coord_ou_problema)} sem coordenada utilizável` : "");
    const l3 = document.createElement("div"); l3.className = "nota";
    l3.textContent = "Contorno estimado a partir dos pontos; nenhum ponto foi movido. Pontos distantes aparecem em cinza.";
    info.append(l1, l2);
    if (p.n_descartados) {
      const bt = document.createElement("button");
      bt.className = "link"; bt.id = "ver-descartados"; bt.textContent = "Mostrar pontos distantes";
      bt.addEventListener("click", verDescartados);
      info.append(bt);
    }
    info.append(l3);
    const vazio = { type: "FeatureCollection", features: [] };
    map.getSource("area").setData(st.area ? { type: "FeatureCollection", features: [areaAtual] } : vazio);
    map.getSource("area-desc").setData(st.area ? {
      type: "FeatureCollection",
      features: (p.descartados || []).map((c, i) => ({ type: "Feature", properties: { id: p.ids_descartados[i] }, geometry: { type: "Point", coordinates: c } })),
    } : vazio);
    atualizar();
    if (enquadrarArea) enquadrar(limitesDeGeojson({ features: [areaAtual] }));
  }

  // Enquadra a área + os pontos descartados (que estão no mesmo município).
  function verDescartados() {
    if (!areaAtual) return;
    let b = limitesDeGeojson({ features: [areaAtual] });
    (areaAtual.properties.descartados || []).forEach(([x, y]) => {
      b = [[Math.min(b[0][0], x), Math.min(b[0][1], y)], [Math.max(b[1][0], x), Math.max(b[1][1], y)]]; });
    enquadrar(b);
  }

  function enquadrarPontosComunidade() {
    map.once("idle", () => {
      const fs = map.querySourceFeatures("cisternas", { sourceLayer: C.camada, filter: exprFiltro() })
        .filter((f) => ["ok", "poucas_casas_decimais", "ponto_duplicado", "na_divisa_municipal"].includes(f.properties.QUALIDADE_COORD));
      if (!fs.length) return;
      let b = [[180, 90], [-180, -90]];
      fs.forEach((f) => { const [x, y] = f.geometry.coordinates; b = [[Math.min(b[0][0], x), Math.min(b[0][1], y)], [Math.max(b[1][0], x), Math.max(b[1][1], y)]]; });
      if (b[1][0] - b[0][0] < 0.005) { b[0][0] -= 0.005; b[1][0] += 0.005; b[0][1] -= 0.005; b[1][1] += 0.005; }
      enquadrar(b);
    });
  }

  // ------------------------------------------------------------------ unidades territoriais especiais
  // Ponto na unidade = coordenada dentro da poligonal oficial (FUNAI / CNUC-MMA); sem poligonal, a unidade
  // informada no registro. Totalizador: cubo próprio (mesmo formato do cubo principal + coluna "ut").
  // Mapa: lista dos IDs dos pontos de cada unidade (expressão "match", consulta por tabela).
  const VAZIO = { type: "FeatureCollection", features: [] };
  const nomeTipoUt = (cod) => (UT.tipos.find((t) => t.cod === cod) || {}).nome || "";
  function unidadesDoPonto(id) {
    if (!UT || !utDoPonto) return null;
    const js = utDoPonto.get(id);
    return js ? js.map((j) => `${UT.unidades[j].nome} (${nomeTipoUt(UT.unidades[j].tipo)})`).join("; ") : null;
  }

  async function carregarUnidades() {
    if (!C.unidades) return;
    try {
      UT = await (await fetch(C.unidades.lista)).json();
      const ids = await (await fetch(C.unidades.ids)).json();
      cuboUt = await carregarCubo(C.unidades.cubo, UT.cubo);
      idsUt = [];
      utDoPonto = new Map();
      for (const [k, v] of Object.entries(ids)) {
        idsUt[+k] = v;
        if (+k < UT.unidades.length) v.forEach((id) => { const a = utDoPonto.get(id); a ? a.push(+k) : utDoPonto.set(id, [+k]); });
      }
    } catch (e) {
      console.warn("Unidades territoriais indisponíveis:", e);
      UT = null;
      $("sec-unidades").classList.add("desabilitado");
      $("f-ut-tipo").disabled = $("f-unidade").disabled = true;
      $("f-unidade").placeholder = "Dados das unidades indisponíveis";
      return;
    }
    UT.tipos.forEach((t) => $("f-ut-tipo").append(new Option(`${t.nome} (${fmt.format(t.unidades)} unidades · ${fmt.format(t.n)} tecnologias)`, t.cod)));
    $("f-ut-tipo").addEventListener("change", (e) => {
      st.utTipo = e.target.value === "" ? null : +e.target.value;
      if (st.ut != null && st.utTipo != null && UT.unidades[st.ut].tipo !== st.utTipo) limparUnidade(true);
      mostrarTipoUt();
      atualizar();
    });
    iniciarBuscaUnidade($("f-unidade"), $("lista-unidades"));
  }

  function candidatasUt() {
    return UT.unidades.map((u, j) => j).filter((j) => {
      const u = UT.unidades[j];
      return (st.utTipo == null || u.tipo === st.utTipo) && (!st.uf || u.ufs.includes(st.uf));
    });
  }
  function iniciarBuscaUnidade(inp, lista) {
    const nomes = UT.unidades.map((u) => norm(`${u.nome} ${u.sigla}`));
    let ativo = -1, itens = [];
    const fechar = () => { lista.hidden = true; ativo = -1; inp.setAttribute("aria-expanded", "false"); };
    const desenhar = () => {
      lista.innerHTML = "";
      itens.forEach((j, k) => {
        const u = UT.unidades[j];
        const li = document.createElement("li");
        li.setAttribute("role", "option");
        li.setAttribute("aria-selected", k === ativo ? "true" : "false");
        li.innerHTML = `<span></span> <small></small>`;
        li.firstChild.textContent = u.nome;
        li.lastChild.textContent = `${nomeTipoUt(u.tipo)} · ${u.ufs.join(", ") || "—"} · ${fmt.format(u.n)} tecnologias`;
        li.addEventListener("mousedown", (e) => { e.preventDefault(); escolher(j); });
        lista.append(li);
      });
      lista.hidden = !itens.length; inp.setAttribute("aria-expanded", String(!lista.hidden));
    };
    const escolher = (j) => { fechar(); inp.blur(); selecionarUnidade(j); };
    const buscar = () => {
      const q = norm(inp.value.trim());
      const cand = candidatasUt();
      if (!q) itens = cand.sort((a, b) => UT.unidades[b].n - UT.unidades[a].n || nomes[a].localeCompare(nomes[b]));
      else {
        const ini = [], meio = [];
        cand.forEach((j) => { const nm = norm(UT.unidades[j].nome); if (nm.startsWith(q)) ini.push(j); else if (nomes[j].includes(q)) meio.push(j); });
        itens = ini.concat(meio);
      }
      itens = itens.slice(0, 300); ativo = itens.length && q ? 0 : -1; desenhar();
    };
    inp.addEventListener("input", buscar);
    inp.addEventListener("focus", () => { if (st.ut == null) buscar(); });
    inp.addEventListener("click", () => { if (lista.hidden) { if (st.ut != null) inp.select(); buscar(); } });
    inp.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") { ativo = Math.min(ativo + 1, itens.length - 1); desenhar(); e.preventDefault(); }
      else if (e.key === "ArrowUp") { ativo = Math.max(ativo - 1, 0); desenhar(); e.preventDefault(); }
      else if (e.key === "Enter" && ativo >= 0) { escolher(itens[ativo]); e.preventDefault(); }
      else if (e.key === "Escape") fechar();
    });
    inp.addEventListener("blur", () => setTimeout(() => {
      fechar();
      if (st.ut != null) inp.value = UT.unidades[st.ut].nome; // desfaz texto digitado sem escolher
    }, 150));
    inp.addEventListener("search", () => { if (!inp.value && st.ut != null) limparUnidade(); });
  }

  async function geojsonUt(nome) {
    if (cacheUt.has(nome)) return cacheUt.get(nome);
    let gj = VAZIO;
    try { const r = await fetch(`${C.unidades.poligonais}/${nome}.geojson`); if (r.ok) gj = await r.json(); } catch (e) { /* sem contorno */ }
    cacheUt.set(nome, gj);
    return gj;
  }
  // Contornos de todas as unidades do tipo escolhido (só sem unidade selecionada); clicáveis.
  // O tipo/unidade pode ser escolhido antes de o mapa terminar de carregar: espera as camadas.
  const camadasUt = () => (map && map.getSource("ut-tipo") ? Promise.resolve() : new Promise((r) => map.once("load", r)));
  async function mostrarTipoUt() {
    if (!map) return;
    await camadasUt();
    const t = st.utTipo;
    if (t == null || st.ut != null) { map.getSource("ut-tipo").setData(VAZIO); return; }
    const gj = await geojsonUt(`tipo_${t}`);
    if (st.utTipo === t && st.ut == null) map.getSource("ut-tipo").setData(gj);
  }

  function infoUnidade(u) {
    const el = $("ut-info");
    el.hidden = false; el.innerHTML = "";
    const b = document.createElement("b"); b.textContent = u.nome;
    const d1 = document.createElement("div");
    d1.textContent = [nomeTipoUt(u.tipo), u.ufs.join(", "), u.fase ? `fase: ${u.fase}` : "", u.esfera ? `esfera: ${u.esfera}` : ""]
      .filter(Boolean).join(" · ");
    const d2 = document.createElement("div");
    d2.textContent = `${fmt.format(u.n)} tecnologias na unidade (sem os demais filtros)`;
    const d3 = document.createElement("div"); d3.className = "nota";
    d3.textContent = u.poligonal
      ? `Poligonal oficial: ${u.fonte}. Contam os pontos cuja coordenada cai dentro dela (sem os marcados como fora do município, de coordenada suspeita).`
      : "Sem poligonal oficial disponível: contam os registros que informam esta unidade.";
    el.append(b, d1, d2, d3);
    if (u.origem === "IBGE") {
      const d4 = document.createElement("div"); d4.className = "nota";
      d4.textContent = "Território do IBGE que não consta da lista de unidades do SIG Cisternas.";
      el.append(d4);
    }
  }

  async function selecionarUnidade(j) {
    const u = UT.unidades[j];
    if (st.mun) limparMunicipio(true);
    st.ut = j;
    if (st.utTipo != null && st.utTipo !== u.tipo) { st.utTipo = null; $("f-ut-tipo").value = ""; }
    if (st.uf && !u.ufs.includes(st.uf)) { st.uf = null; $("f-uf").value = ""; }
    if (map.getLayer("selecao")) fecharFicha();
    $("f-unidade").value = u.nome;
    $("sec-unidades").open = true;
    infoUnidade(u);
    mostrarLimite(null);
    mostrarTipoUt();
    await camadasUt();
    if (st.ut !== j) return;
    map.getSource("ut-sel").setData(VAZIO);
    if (u.bbox) enquadrar(u.bbox);
    atualizar();
    if (u.poligonal) {
      const gj = await geojsonUt(u.id);
      if (st.ut === j) map.getSource("ut-sel").setData(gj);
    }
  }

  function limparUnidade(semEnquadrar) {
    st.ut = null;
    $("f-unidade").value = "";
    $("ut-info").hidden = true;
    if (map && map.getSource("ut-sel")) map.getSource("ut-sel").setData(VAZIO);
    mostrarTipoUt();
    if (!semEnquadrar) {
      if (st.uf) { const u = resumo.ufs.find((x) => x.sigla === st.uf); enquadrar(u.bbox); mostrarLimite("uf", u.cod); }
      else enquadrar(C.limitesIniciais);
    }
    atualizar();
  }

  // ------------------------------------------------------------------ busca de município
  const norm = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  function iniciarBusca(inp, lista) {
    const nomes = resumo.municipios.map((m) => norm(m.nome));
    let ativo = -1, itens = [];
    const fechar = () => { lista.hidden = true; ativo = -1; inp.setAttribute("aria-expanded", "false"); };
    const desenhar = () => {
      lista.innerHTML = "";
      itens.forEach((i, k) => {
        const m = resumo.municipios[i];
        const li = document.createElement("li");
        li.setAttribute("role", "option");
        li.setAttribute("aria-selected", k === ativo ? "true" : "false");
        li.innerHTML = `<span></span> <small></small>`;
        li.firstChild.textContent = m.nome;
        li.lastChild.textContent = `${m.uf} · ${fmt.format(m.n)} tecnologias`;
        li.addEventListener("mousedown", (e) => { e.preventDefault(); escolher(i); });
        lista.append(li);
      });
      lista.hidden = !itens.length; inp.setAttribute("aria-expanded", String(!lista.hidden));
    };
    const escolher = (i) => { fechar(); inp.blur(); selecionarMunicipio(i); };
    inp.addEventListener("input", () => {
      const q = norm(inp.value.split(" — ")[0].trim());
      if (!q) { itens = []; desenhar(); return; }
      const ini = [], meio = [];
      nomes.forEach((n, i) => {
        if (st.uf && resumo.municipios[i].uf !== st.uf) return;
        if (n.startsWith(q)) ini.push(i); else if (n.includes(q)) meio.push(i);
      });
      itens = ini.concat(meio).slice(0, 12); ativo = itens.length ? 0 : -1; desenhar();
    });
    inp.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") { ativo = Math.min(ativo + 1, itens.length - 1); desenhar(); e.preventDefault(); }
      else if (e.key === "ArrowUp") { ativo = Math.max(ativo - 1, 0); desenhar(); e.preventDefault(); }
      else if (e.key === "Enter" && ativo >= 0) { escolher(itens[ativo]); e.preventDefault(); }
      else if (e.key === "Escape") fechar();
    });
    inp.addEventListener("blur", () => setTimeout(fechar, 150));
    // apagar o texto do campo (x do campo de busca) remove o filtro de município
    inp.addEventListener("search", () => { if (!inp.value && st.mun) limparMunicipio(); });
  }

  // ------------------------------------------------------------------ painel de filtros
  // Segundo nível: só os contratos da parceria escolhida. Com um único contrato, ele já aparece
  // selecionado (o filtro da parceria equivale ao do contrato, então st.contrato fica nulo).
  function preencherContratos() {
    const sel = $("f-contrato"), p = st.parceria == null ? null : resumo.parcerias[st.parceria];
    sel.innerHTML = "";
    if (!p) {
      sel.append(new Option("Selecione uma parceria antes", ""));
      sel.disabled = true; st.contrato = null; return;
    }
    const um = p.contratos.length === 1;
    if (!um) sel.append(new Option(`Todos (${p.contratos.length})`, ""));
    p.contratos.forEach((i) => {
      const c = resumo.contratos[i], o = new Option(c.rotulo, um ? "" : i);
      o.title = `${c.nome || c.executora} — ${fmt.format(c.n)} tecnologias`;
      sel.append(o);
    });
    sel.disabled = um;
    if (st.contrato != null && p.contratos.includes(st.contrato)) sel.value = st.contrato;
    else { st.contrato = null; sel.value = ""; }
  }

  function iniciarPainel() {
    $("logo-barra").src = C.logoBarra;
    if (C.textoMapa) { $("texto-mapa").textContent = C.textoMapa; $("texto-mapa").hidden = false; }
    else { $("logo-mapa").src = C.logoMapa; $("logo-mapa").hidden = false; }
    if (celular()) document.body.classList.add("painel-fechado");
    const alternar = (abrir) => {
      document.body.classList.toggle("painel-fechado", !abrir);
      $("btn-menu").setAttribute("aria-expanded", String(abrir));
      setTimeout(reenquadrarInicial, 230); // depois da transição do painel
    };
    let tRes;
    window.addEventListener("resize", () => { clearTimeout(tRes); tRes = setTimeout(reenquadrarInicial, 200); });
    $("btn-menu").addEventListener("click", () => alternar(document.body.classList.contains("painel-fechado")));
    $("btn-fechar-painel").addEventListener("click", () => alternar(false));

    // Tempo
    let dmin = 1e9, dmax = 0;
    for (const d of cubo.dia) { if (d < dmin) dmin = d; if (d > dmax) dmax = d; }
    const y0 = +deDia(dmin).slice(0, 4), y1 = +deDia(dmax).slice(0, 4);
    for (let y = y1; y >= y0; y--) $("tempo-ano").append(new Option(y, y));
    $("tempo-mes").min = deDia(dmin).slice(0, 7); $("tempo-mes").max = deDia(dmax).slice(0, 7);
    $("tempo-de").min = $("tempo-ate").min = deDia(dmin); $("tempo-de").max = $("tempo-ate").max = deDia(dmax);
    document.querySelectorAll('input[name="tempo"]').forEach((r) => r.addEventListener("change", () => {
      st.tempo = r.value;
      document.querySelectorAll(".tempo-campo").forEach((el) => { el.hidden = el.dataset.modo !== st.tempo; });
      if (st.tempo === "ano") st.ano = $("tempo-ano").value;
      if (st.tempo === "mes" && !$("tempo-mes").value) { $("tempo-mes").value = deDia(dmax).slice(0, 7); }
      st.mes = $("tempo-mes").value;
      atualizar();
    }));
    $("tempo-ano").addEventListener("change", (e) => { st.ano = e.target.value; atualizar(); });
    $("tempo-mes").addEventListener("change", (e) => { st.mes = e.target.value; atualizar(); });
    $("tempo-de").addEventListener("change", (e) => { st.de = e.target.value || null; atualizar(); });
    $("tempo-ate").addEventListener("change", (e) => { st.ate = e.target.value || null; atualizar(); });

    // UF
    resumo.ufs.forEach((u) => $("f-uf").append(new Option(`${u.sigla} — ${u.nome} (${fmt.format(u.n)})`, u.sigla)));
    $("f-uf").addEventListener("change", (e) => {
      st.uf = e.target.value || null;
      if (st.mun && resumo.municipios[st.munIdx].uf !== st.uf) limparMunicipio(true);
      if (st.ut != null && st.uf && !UT.unidades[st.ut].ufs.includes(st.uf)) limparUnidade(true);
      if (st.ut != null) { atualizar(); return; }
      if (st.uf) {
        const u = resumo.ufs.find((x) => x.sigla === st.uf);
        enquadrar(u.bbox); mostrarLimite("uf", u.cod);
      } else { mostrarLimite(null); enquadrar(C.limitesIniciais); }
      atualizar();
    });
    $("f-comunidade").addEventListener("change", (e) => selecionarComunidade(e.target.value));
    $("f-calor").addEventListener("change", (e) => { st.calor = e.target.checked; atualizar(); });
    $("f-area").addEventListener("change", (e) => { st.area = e.target.checked; mostrarArea(false); });
    $("f-ocultar-fora").addEventListener("change", (e) => { st.ocultarFora = e.target.checked; atualizar(); });

    // Modelos
    const lista = $("lista-modelos");
    resumo.modelos.forEach((m) => {
      st.modelos.add(m.cod);
      const l = document.createElement("label");
      l.dataset.cod = m.cod;
      l.innerHTML = `<input type="checkbox" checked><span class="bola" style="display:none"></span><span></span><small></small>`;
      l.children[2].textContent = m.nome;
      l.children[3].textContent = fmt.format(m.n);
      l.title = `Modelo ${m.cod} · ${m.uso} · ${m.finalidade}`;
      l.firstChild.addEventListener("change", (e) => {
        e.target.checked ? st.modelos.add(m.cod) : st.modelos.delete(m.cod);
        atualizar();
      });
      lista.append(l);
    });
    const todosModelos = (sim) => {
      lista.querySelectorAll("input").forEach((i) => { i.checked = sim; });
      st.modelos = new Set(sim ? resumo.modelos.map((m) => m.cod) : []);
      atualizar();
    };
    const mais = $("mod-mais");
    const rotMais = () => { mais.textContent = lista.classList.contains("recolhida") ? `mostrar todos (${resumo.modelos.length})` : "mostrar menos"; };
    mais.hidden = resumo.modelos.length <= 8; rotMais();
    mais.addEventListener("click", () => { lista.classList.toggle("recolhida"); rotMais(); });
    $("mod-todos").addEventListener("click", () => todosModelos(true));
    $("mod-nenhum").addEventListener("click", () => todosModelos(false));

    // Parceria / contrato
    resumo.parcerias.forEach((p, i) => {
      const o = new Option(p.rotulo, i);
      o.title = `${p.nome || p.parceira} — ${fmt.format(p.n)} tecnologias`;
      $("f-parceria").append(o);
    });
    $("f-parceria").addEventListener("change", (e) => {
      st.parceria = e.target.value === "" ? null : +e.target.value; st.contrato = null;
      preencherContratos(); atualizar(); enquadrarParceria();
    });
    preencherContratos();
    $("f-contrato").addEventListener("change", (e) => {
      st.contrato = e.target.value === "" ? null : +e.target.value; atualizar(); enquadrarParceria();
    });

    // Cores
    document.querySelectorAll('input[name="cor"]').forEach((r) => r.addEventListener("change", () => {
      st.cor = r.value;
      document.querySelectorAll(".lista-check .bola").forEach((b) => {
        b.style.display = st.cor === "modelo" ? "inline-block" : "none";
        b.style.background = coresModelo[b.parentElement.dataset.cod];
      });
      atualizar();
    }));

    // Limpar
    $("btn-limpar").addEventListener("click", () => {
      document.querySelector('input[name="tempo"][value="todos"]').click();
      st.de = st.ate = null; $("tempo-de").value = $("tempo-ate").value = "";
      st.parceria = null; $("f-parceria").value = ""; st.contrato = null; preencherContratos();
      if (UT) { st.utTipo = null; $("f-ut-tipo").value = ""; limparUnidade(true); mostrarTipoUt(); }
      st.uf = null; $("f-uf").value = "";
      lista.querySelectorAll("input").forEach((i) => { i.checked = true; });
      st.modelos = new Set(resumo.modelos.map((m) => m.cod));
      limparMunicipio();
    });

    document.querySelectorAll("#base button").forEach((b) => b.addEventListener("click", () => { st.base = b.dataset.base; aplicarBase(); }));
  }

  // ------------------------------------------------------------------ ficha
  function linha(dt, dd) { return dd == null || dd === "" ? "" : `<dt>${dt}</dt><dd>${esc(dd)}</dd>`; }
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  function abrirFicha(feats) {
    fichaLista = feats; fichaPos = 0;
    $("ficha").hidden = false;
    desenharFicha();
  }
  function desenharFicha() {
    const f = fichaLista[fichaPos], p = f.properties;
    const [x, y] = f.geometry.coordinates;
    const mod = resumo.modelos.find((m) => m.cod === String(p.NU_MODELO_TECNOLOGIA)) || {};
    $("ficha-titulo").textContent = p.SG_TECNOLOGIA || "Tecnologia";
    $("ficha-nav").hidden = fichaLista.length < 2;
    $("ficha-pos").textContent = `${fichaPos + 1} de ${fichaLista.length} tecnologias neste ponto`;
    const q = p.QUALIDADE_COORD || "ok";
    const ct = contratoDoPonto(p);
    $("ficha-corpo").innerHTML = `
      <dl>
        ${linha("Modelo", `${p.NU_MODELO_TECNOLOGIA}${mod.uso ? ` · ${mod.uso} · ${mod.finalidade}` : ""}`)}
        ${linha("Comunidade", p.NO_COMUNIDADE)}
        ${linha("Unidade territorial", unidadesDoPonto(p.ID_TEC_SOC_CONSTRUIDA))}
        ${linha("Município", `${p.NO_MUNICIPIO} — ${p.SG_UF}`)}
        ${linha("Código IBGE", p.CO_IBGE)}
        ${linha("Coordenadas", `${y.toFixed(6)}, ${x.toFixed(6)}`)}
        ${linha("Pessoas na família", p.QT_PESSOA_FAMILIA)}
        ${linha("Início da obra", dataBR(p.DT_INICIO_CONSTR))}
        ${linha("Conclusão", dataBR(p.DT_FIM_CONSTR))}
        ${linha("Cadastro", p.DT_CRIACAO ? dataBR(p.DT_CRIACAO) : null)}
        ${linha("Data da informação", p.DT_INFO ? dataBR(p.DT_INFO) : null)}
        ${linha("Parceria", ct ? resumo.parcerias[ct.parceria].rotulo : null)}
        ${linha("Parceira", ct && resumo.parcerias[ct.parceria].nome || p.SG_ENTIDADE_PARCEIRA)}
        ${linha("Contrato", ct ? ct.rotulo : p.CONTRATO)}
        ${linha("Executora", ct && ct.nome || p.SG_ENTIDADE_EXECUTORA)}
        ${linha("Identificador", p.ID_TEC_SOC_CONSTRUIDA)}
      </dl>
      <div class="qualidade ${q === "ok" ? "ok" : "problema"}">
        <b>Coordenada: ${esc(ROTULO_QUALIDADE[q] || q)}</b><br>${esc(textoMunicipio(p, q) || EXPLICA_QUALIDADE[q] || "")}
      </div>
      <p class="ficha-nota">Ficha pública: não inclui nome, CPF nem endereço do beneficiário.
        Coordenadas como registradas na base (ainda não corrigidas); precisão de exibição ≈ 1 m.</p>`;
    map.setFilter("selecao", ["==", ["get", "ID_TEC_SOC_CONSTRUIDA"], p.ID_TEC_SOC_CONSTRUIDA]);
  }
  let idxContrato;
  function contratoDoPonto(p) {
    if (!idxContrato) {
      idxContrato = new Map();
      resumo.contratos.forEach((c) => idxContrato.set(`${c.contrato}|${c.executora}|${c.parceira}`, c));
    }
    return idxContrato.get(`${p.CONTRATO}|${p.SG_ENTIDADE_EXECUTORA}|${p.SG_ENTIDADE_PARCEIRA}`) || null;
  }
  // Texto específico quando o ponto está fora do município informado (teste com a malha do IBGE).
  function textoMunicipio(p, q) {
    if (q !== "fora_do_municipio" && q !== "na_divisa_municipal") return "";
    const d = Number(p.DIST_LIMITE_MUN_M);
    const dist = isFinite(d) ? (d >= 1000 ? `${(d / 1000).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} km` : `${Math.round(d)} m`) : "";
    const onde = p.NO_MUNICIPIO_PONTO ? `o ponto cai em ${p.NO_MUNICIPIO_PONTO}` : "o ponto não cai em nenhum município (mar ou fora do limite nacional)";
    const base = `Fora do município informado: ${onde}` + (dist ? `, a ${dist} do limite de ${p.NO_MUNICIPIO} — ${p.SG_UF}.` : ".");
    return q === "fora_do_municipio"
      ? `${base} Pode ter sido registrado no município errado ou com coordenada imprecisa.`
      : `${base} Como está a menos de 1 km da divisa, pode ser só imprecisão do limite ou do GPS; o ponto é considerado utilizável.`;
  }

  function fecharFicha() {
    $("ficha").hidden = true;
    if (map.getLayer("selecao")) map.setFilter("selecao", ["==", ["get", "ID_TEC_SOC_CONSTRUIDA"], -1]);
  }

  // ------------------------------------------------------------------ mapa
  function iniciarMapa() {
    const protocolo = new pmtiles.Protocol();
    maplibregl.addProtocol("pmtiles", protocolo.tile);
    map = new maplibregl.Map({
      container: "mapa",
      style: C.estiloMapa,
      bounds: C.limitesIniciais,
      fitBoundsOptions: { padding: { top: 76, bottom: 56, left: celular() ? 20 : 370, right: 30 } },
      attributionControl: { compact: true },
      maxZoom: 19,
    });
    window.__mapa = map;
    // Garante que o mapa acompanhe o tamanho do container (janela maximizada, zoom do navegador etc.).
    if (window.ResizeObserver) new ResizeObserver(() => map.resize()).observe(map.getContainer());
    // A página não deve rolar nunca (o painel tem rolagem própria).
    window.addEventListener("scroll", () => { if (window.scrollX || window.scrollY) window.scrollTo(0, 0); });
    map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "bottom-right");
    map.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-right");

    map.on("load", () => {
      const layers = map.getStyle().layers;
      baseLayers = layers.map((l) => ({ id: l.id, vis: (l.layout && l.layout.visibility) || "visible" }));
      const primeiro = layers.find((l) => l.type !== "background");
      map.addSource("satelite", {
        type: "raster", tiles: [C.satelite.url], tileSize: C.satelite.tamanho || 256,
        maxzoom: C.satelite.maxzoom || 19, attribution: C.satelite.atribuicao,
      });
      map.addLayer({ id: "satelite", type: "raster", source: "satelite" }, primeiro && primeiro.id);

      map.addSource("limite", { type: "geojson", data: { type: "FeatureCollection", features: [] }, attribution: C.ibge.atribuicao });
      map.addLayer({ id: "limite-sombra", type: "line", source: "limite", paint: { "line-color": "#000", "line-opacity": 0.35, "line-width": 3.5 } });
      map.addLayer({ id: "limite-linha", type: "line", source: "limite", paint: { "line-color": "#ffffff", "line-width": 1.6, "line-dasharray": [3, 2] } });

      map.addSource("area", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
      map.addLayer({ id: "area-preench", type: "fill", source: "area", paint: { "fill-color": C.corArea, "fill-opacity": 0.18 } });
      map.addLayer({ id: "area-sombra", type: "line", source: "area", paint: { "line-color": "#000", "line-opacity": 0.45, "line-width": 5 } });
      map.addLayer({ id: "area-linha", type: "line", source: "area", paint: { "line-color": C.corArea, "line-width": 2.5 } });

      // Unidades territoriais: contornos do tipo escolhido (clicáveis) e a unidade selecionada.
      if (C.unidades) {
        const cu = C.unidades.cor;
        map.addSource("ut-tipo", { type: "geojson", data: VAZIO, attribution: C.unidades.atribuicao });
        map.addLayer({ id: "ut-tipo-preench", type: "fill", source: "ut-tipo", paint: { "fill-color": cu, "fill-opacity": 0.1 } });
        map.addLayer({ id: "ut-tipo-linha", type: "line", source: "ut-tipo", paint: { "line-color": cu, "line-width": 1.2, "line-opacity": 0.9 } });
        map.addSource("ut-sel", { type: "geojson", data: VAZIO, attribution: C.unidades.atribuicao });
        map.addLayer({ id: "ut-sel-preench", type: "fill", source: "ut-sel", paint: { "fill-color": cu, "fill-opacity": 0.12 } });
        map.addLayer({ id: "ut-sel-sombra", type: "line", source: "ut-sel", paint: { "line-color": "#000", "line-opacity": 0.4, "line-width": 4.5 } });
        map.addLayer({ id: "ut-sel-linha", type: "line", source: "ut-sel", paint: { "line-color": cu, "line-width": 2.2 } });
        const dica = new maplibregl.Popup({ closeButton: false, closeOnClick: false, className: "dica-ut", offset: 8 });
        map.on("mousemove", "ut-tipo-preench", (e) => {
          const p = e.features[0].properties;
          map.getCanvas().style.cursor = map.getCanvas().style.cursor || "pointer";
          dica.setLngLat(e.lngLat).setText(`${p.nome} · ${fmt.format(p.n)} tecnologias`).addTo(map);
        });
        map.on("mouseleave", "ut-tipo-preench", () => { dica.remove(); map.getCanvas().style.cursor = ""; });
      }

      // O mesmo arquivo de tiles em DUAS fontes: "cisternas" só é usada do zoom 9 em diante (tiles com precisão
      // total) e "cisternas-amostra" só abaixo do zoom 9. Nos zooms baixos o GDAL reduz a precisão das
      // coordenadas dos tiles densos (grade de ~1,2 km no z8); com fontes separadas esses tiles nunca são
      // reaproveitados (ampliados) como "tile pai" ao aproximar, o que desenhava os pontos numa grade.
      const urlPontos = "pmtiles://" + new URL(C.tiles, location.href).href;
      map.addSource("cisternas", { type: "vector", url: urlPontos, attribution: C.atribuicaoDados });
      map.addSource("cisternas-amostra", { type: "vector", url: urlPontos });
      map.addLayer({
        id: "calor", type: "heatmap", source: "cisternas", "source-layer": C.camada, minzoom: C.zoomCompleto,
        layout: { visibility: "none" },
        paint: {
          "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 8, 12, 12, 22, 16, 45],
          "heatmap-intensity": ["interpolate", ["linear"], ["zoom"], 8, 0.8, 15, 2],
          "heatmap-opacity": 0.85,
        },
      });
      // Pontos de zoom baixo (um arquivo por zoom, desbaste por pixel); cada camada só no seu zoom.
      if (C.pontosBaixo) {
        for (let z = 0; z <= C.pontosBaixo.zmax; z++) {
          const id = `pb-z${z}`;
          map.addSource(id, { type: "vector", url: "pmtiles://" + new URL(C.pontosBaixo.url.replace("{z}", z), location.href).href,
                              attribution: C.atribuicaoDados });
          map.addLayer({
            id, type: "circle", source: id, "source-layer": "pontos",
            minzoom: z === 0 ? 0 : z, maxzoom: z === C.pontosBaixo.zmax ? C.zoomCompleto : z + 1,
            paint: { "circle-color": C.corPadrao, "circle-radius": RAIO, "circle-opacity": OPAC, "circle-stroke-width": 0 },
          });
          map.on("mouseenter", id, () => { map.getCanvas().style.cursor = "zoom-in"; });
          map.on("mouseleave", id, () => { map.getCanvas().style.cursor = ""; });
        }
      }
      // Amostra dos tiles completos em zoom baixo: só usada quando há filtros que os pontos de zoom baixo
      // (desbaste por pixel) não conhecem (município, mês/intervalo, cor por qualidade).
      map.addLayer({
        id: "pontos-amostra", type: "circle", source: "cisternas-amostra", "source-layer": C.camada,
        maxzoom: C.zoomCompleto, layout: { visibility: "none" },
        paint: { "circle-color": C.corPadrao, "circle-radius": RAIO, "circle-opacity": OPAC, "circle-stroke-width": 0 },
      });
      map.addLayer({
        id: CAMADA_PONTOS, type: "circle", source: "cisternas", "source-layer": C.camada, minzoom: C.zoomCompleto,
        paint: {
          "circle-color": C.corPadrao,
          "circle-radius": RAIO,
          "circle-stroke-width": CONTORNO,
          "circle-stroke-color": "rgba(0,0,0,0.6)",
          "circle-opacity": OPAC,
        },
      });
      // Pontos descartados da área: desenhados na posição ORIGINAL (mesma coordenada da base).
      map.addSource("area-desc", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
      map.addLayer({
        id: "descartados", type: "circle", source: "area-desc",
        paint: {
          "circle-color": "#b0b0b0",
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 6, 5, 12, 7, 15, 9, 18, 11],
          "circle-stroke-color": "#ff5252", "circle-stroke-width": 2.5, "circle-opacity": 0.95,
        },
      });
      map.addLayer({
        id: "selecao", type: "circle", source: "cisternas", "source-layer": C.camada, minzoom: C.zoomCompleto,
        filter: ["==", ["get", "ID_TEC_SOC_CONSTRUIDA"], -1],
        paint: { "circle-radius": 11, "circle-color": "rgba(0,0,0,0)", "circle-stroke-color": "#ffffff", "circle-stroke-width": 3 },
      });

      map.on("mouseenter", CAMADA_PONTOS, () => { map.getCanvas().style.cursor = "pointer"; });
      map.on("mouseleave", CAMADA_PONTOS, () => { map.getCanvas().style.cursor = ""; });
      map.on("click", (e) => {
        const r = 5;
        const caixa = [[e.point.x - r, e.point.y - r], [e.point.x + r, e.point.y + r]];
        const fs = map.queryRenderedFeatures(caixa, { layers: [CAMADA_PONTOS, "pontos-amostra"] });
        if (!fs.length) {
          const baixos = camadasBaixo().filter((id) => map.getLayer(id));
          const fb = baixos.length ? map.queryRenderedFeatures(caixa, { layers: baixos }) : [];
          if (fb.length) { map.easeTo({ center: fb[0].geometry.coordinates, zoom: Math.max(C.zoomCompleto + 1, map.getZoom() + 3) }); return; }
          const fu = map.getLayer("ut-tipo-preench") ? map.queryRenderedFeatures(e.point, { layers: ["ut-tipo-preench"] }) : [];
          if (fu.length) { selecionarUnidade(fu[0].properties.i); return; }
          fecharFicha(); return;
        }
        const vistos = new Set();
        abrirFicha(fs.filter((f) => !vistos.has(f.properties.ID_TEC_SOC_CONSTRUIDA) && vistos.add(f.properties.ID_TEC_SOC_CONSTRUIDA)));
      });
      aplicarBase();
      atualizar();
      reenquadrarInicial();
      map.on("movestart", (e) => { if (e.originalEvent) vistaInicial = false; });
    });
    map.on("error", (e) => { if (e && e.error) console.warn("Mapa:", e.error.message || e.error); });
  }

  // ------------------------------------------------------------------ início
  async function iniciar() {
    aviso("Carregando dados…");
    iniciarMapa();
    try {
      resumo = await (await fetch(C.resumo)).json();
      cubo = await carregarCubo();
    } catch (e) {
      aviso("Erro ao carregar os dados do mapa. Abra a página pelo servidor local (servir.bat).");
      throw e;
    }
    resumo.ufs.forEach((u, i) => { idxUf[u.sigla] = i; });
    munUfIdx = new Uint8Array(resumo.municipios.length);
    resumo.municipios.forEach((m, i) => { munUfIdx[i] = idxUf[m.uf]; munPorCod[m.cod] = i; });
    iniciarCores();
    iniciarPainel();
    await carregarUnidades();
    iniciarBusca($("busca-municipio"), $("lista-municipios"));
    iniciarBusca($("f-municipio"), $("lista-municipios-painel"));
    $("btn-fechar-ficha").addEventListener("click", fecharFicha);
    $("ficha-ant").addEventListener("click", () => { fichaPos = (fichaPos - 1 + fichaLista.length) % fichaLista.length; desenharFicha(); });
    $("ficha-prox").addEventListener("click", () => { fichaPos = (fichaPos + 1) % fichaLista.length; desenharFicha(); });
    atualizar();
    aviso(null);
    window.__app = { st, contar, resumo, selecionarMunicipio, munPorCod, area: () => areaAtual,
      selecionarUnidade, limparUnidade, unidades: () => UT };
  }
  iniciar();
})();
