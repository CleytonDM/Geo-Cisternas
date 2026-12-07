"""
teste_site.py — Teste de ponta a ponta do mapa (Playwright + Chrome do sistema).

Pré-requisitos: servidor rodando (servir.bat ou `python site\\servir.py`), e
    .venv\\Scripts\\python -m pip install playwright
Uso:
    .venv\\Scripts\\python testes\\teste_site.py [--url http://localhost:8000/] [--capturas]

Confere: carga com pontos, troca satélite/mapa, filtros + totalizador comparado com
contagens calculadas no parquet público, clique abrindo a ficha, contorno do município,
cor por modelo e ausência de erros no console. Só imprime agregados.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import duckdb
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[1]
PQ = (RAIZ / "dados" / "publicos" / "cisternas_publico.parquet").as_posix()
REF = "coalesce(DT_FIM_CONSTR, DT_INICIO_CONSTR)::DATE"
resultados: list[tuple[str, bool, str]] = []


def ok(nome: str, cond: bool, det: str = "") -> None:
    resultados.append((nome, bool(cond), det))
    print(("OK   " if cond else "FALHA") + f"  {nome}  {det}")


def esperado(where: str) -> int:
    return duckdb.sql(f"SELECT count(*) FROM read_parquet('{PQ}') WHERE {where}").fetchall()[0][0]


def total_tela(page) -> int:
    return int(page.inner_text("#total-num").replace(".", "").strip())


def esperar_mapa(page, ms=60000):
    page.wait_for_function("window.__mapa && window.__mapa.loaded() && window.__mapa.areTilesLoaded()", timeout=ms)
    page.wait_for_timeout(800)


JS_DENTRO = """(() => { const m = window.__mapa, a = window.__app.area();
  if (!a) return null;
  const polys = a.geometry.type === 'Polygon' ? [a.geometry.coordinates] : a.geometry.coordinates;
  const anel = (r, x, y) => { let d = false; for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
      const [xi, yi] = r[i], [xj, yj] = r[j];
      if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) d = !d; } return d; };
  const dentro = (x, y) => polys.some(p => anel(p[0], x, y) && !p.slice(1).some(h => anel(h, x, y)));
  const desc = new Set(a.properties.ids_descartados);
  const vistos = new Map();
  for (const f of m.queryRenderedFeatures({layers: ['pontos']})) vistos.set(f.properties.ID_TEC_SOC_CONSTRUIDA, f.geometry.coordinates);
  let ok = 0, fora = 0, descVis = 0;
  for (const [id, [x, y]] of vistos) { if (desc.has(id)) { descVis++; continue; } dentro(x, y) ? ok++ : fora++; }
  return {props: {n_total: a.properties.n_total, n_na_area: a.properties.n_na_area, n_descartados: a.properties.n_descartados,
          area_km2: a.properties.area_km2}, ok, fora, descVis,
          info: document.getElementById('area-info').innerText,
          nDescFiltro: (a.properties.descartados || []).length};
})()"""


def escolher_comunidade(page, cod: str, nome: str) -> None:
    page.evaluate(f"window.__app.selecionarMunicipio(window.__app.munPorCod['{cod}'])")
    page.fill("#f-comunidade", nome)
    page.dispatch_event("#f-comunidade", "change")
    page.wait_for_function("!document.getElementById('area-info').hidden", timeout=30000)
    page.wait_for_timeout(1500)
    esperar_mapa(page)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000/")
    ap.add_argument("--capturas", action="store_true")
    args = ap.parse_args()
    capt = RAIZ / "docs" / "capturas"
    capt.mkdir(parents=True, exist_ok=True)

    # Combinações de teste escolhidas a partir do próprio parquet público.
    mun_cod, mun_nome, mun_uf = duckdb.sql(
        f"SELECT CO_IBGE, any_value(NO_MUNICIPIO), any_value(SG_UF) FROM read_parquet('{PQ}') "
        "WHERE SG_UF='PE' GROUP BY 1 ORDER BY count(*) DESC LIMIT 1").fetchall()[0]
    # Parceria (instrumento) com vários contratos, de uma parceira que tem outros instrumentos
    # (exercita o filtro por lista de contratos); e o maior contrato dela.
    ano_pc, nu_pc, parc, uf_pc = duckdb.sql(
        f"SELECT ANO_INSTRUMENTO, NU_INSTRUMENTO, any_value(SG_ENTIDADE_PARCEIRA), mode(SG_UF) FROM read_parquet('{PQ}') "
        f"WHERE SG_ENTIDADE_PARCEIRA <> 'AP1MC' AND SG_ENTIDADE_PARCEIRA IN (SELECT SG_ENTIDADE_PARCEIRA FROM read_parquet('{PQ}') "
        "GROUP BY 1 HAVING count(DISTINCT (ANO_INSTRUMENTO, NU_INSTRUMENTO)) > 1) GROUP BY 1, 2 "
        "HAVING count(DISTINCT (NU_CONTRATO, ANO_CONTRATO, SG_ENTIDADE_EXECUTORA)) > 1 ORDER BY count(*) DESC LIMIT 1").fetchall()[0]
    W_PC = f"ANO_INSTRUMENTO={ano_pc} AND NU_INSTRUMENTO='{nu_pc}'"
    contratos_pc = {f"{c}|{x}" for c, x in duckdb.sql(
        f"SELECT DISTINCT NU_CONTRATO || '/' || ANO_CONTRATO, SG_ENTIDADE_EXECUTORA FROM read_parquet('{PQ}') WHERE {W_PC}").fetchall()}
    ct, exe, uf_ct = duckdb.sql(
        f"SELECT NU_CONTRATO || '/' || ANO_CONTRATO, SG_ENTIDADE_EXECUTORA, mode(SG_UF) FROM read_parquet('{PQ}') "
        f"WHERE {W_PC} GROUP BY 1, 2 ORDER BY count(*) DESC LIMIT 1").fetchall()[0]
    ano_um, nu_um = duckdb.sql(
        f"SELECT ANO_INSTRUMENTO, NU_INSTRUMENTO FROM read_parquet('{PQ}') GROUP BY 1, 2 "
        "HAVING count(DISTINCT (NU_CONTRATO, ANO_CONTRATO, SG_ENTIDADE_EXECUTORA)) = 1 ORDER BY count(*) DESC LIMIT 1").fetchall()[0]

    mes = duckdb.sql(
        f"SELECT strftime({REF}, '%Y-%m') FROM read_parquet('{PQ}') WHERE CO_IBGE='{mun_cod}' "
        "AND NU_MODELO_TECNOLOGIA='1' GROUP BY 1 ORDER BY count(*) DESC LIMIT 1").fetchall()[0][0]

    erros: list[str] = []
    with sync_playwright() as p:
        nav = p.chromium.launch(channel="chrome", headless=True,
                                args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        page = nav.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page.on("console", lambda m: erros.append(f"{m.text} [{(m.location or {}).get('url', '')[:80]}]") if m.type == "error" else None)
        page.on("pageerror", lambda e: erros.append(str(e)))
        rede: list[str] = []
        page.on("requestfailed", lambda r: rede.append(r.url.split("/")[2] if "//" in r.url else r.url))
        page.goto(args.url, wait_until="load")
        page.wait_for_function("window.__app !== undefined", timeout=60000)
        esperar_mapa(page)

        # 1. Carga inicial
        # zoom baixo: pontos com desbaste por pixel (camadas pb-z*) + camada principal a partir do z9
        JS_PB = ("(() => { const ls = [...Array(9).keys()].map(z => 'pb-z' + z).filter(l => window.__mapa.getLayer(l)"
                 " && window.__mapa.getLayoutProperty(l, 'visibility') !== 'none'); return ls; })()")
        n_pb = page.evaluate(f"(() => {{ const ls = {JS_PB}; return ls.length ? window.__mapa.queryRenderedFeatures({{layers: ls}}).length : 0; }})()")
        ok("carga inicial com pontos (desbaste por pixel em zoom baixo)", n_pb > 1000, f"{n_pb} pontos renderizados")
        ok("totalizador sem filtro", total_tela(page) == esperado("true"), f"tela={total_tela(page)}")
        if args.capturas:
            page.screenshot(path=str(capt / "01_inicial.png"))

        # 1b. Menu: visão inicial no Brasil, "Limpar" desabilitado, chips, campo de município no painel
        c = page.evaluate("(() => { const m = window.__mapa, p = document.getElementById('painel').offsetWidth;"
                          " const w = m.getContainer().clientWidth, h = m.getContainer().clientHeight;"
                          " return m.unproject([(p + w) / 2, h / 2]).toArray(); })()")
        ok("visão inicial: Brasil no centro da área visível (fora do painel)", -60 <= c[0] <= -38 and -22 <= c[1] <= 2, f"centro útil={c[0]:.1f},{c[1]:.1f}")
        ok("'Limpar filtros' desabilitado sem filtro", page.is_disabled("#btn-limpar"))
        page.select_option("#f-uf", "PB")
        page.wait_for_timeout(300)
        n_chips = page.locator("#chips .chip").count()
        page.click("#chips .chip button")
        page.wait_for_timeout(300)
        ok("chip de filtro ativo aparece e remove o filtro", n_chips == 1 and page.input_value("#f-uf") == "" and total_tela(page) == esperado("true"))
        page.fill("#f-municipio", mun_nome)
        page.wait_for_selector("#lista-municipios-painel li")
        page.keyboard.press("Enter")
        page.wait_for_timeout(300)
        ok("campo de município no painel (sincronizado com a busca do topo)",
           page.evaluate("window.__app.st.mun") == mun_cod and page.input_value("#busca-municipio").startswith(mun_nome))
        page.click("#btn-limpar")
        esperar_mapa(page)

        # 1c. Seletor "Ocultar pontos fora do município" (ligado por padrão)
        MERC = '"GE_LATITUDE" IS NOT NULL AND "GE_LONGITUDE" IS NOT NULL AND abs("GE_LATITUDE") <= 85.0511 AND abs("GE_LONGITUDE") <= 180'
        VIS = "(coalesce(CO_IBGE_PONTO = CO_IBGE, false) OR coalesce(DIST_LIMITE_MUN_M, 1e12) <= 1000)"
        e_vis, e_ocu = esperado(f"{MERC} AND {VIS}"), esperado(f"{MERC} AND NOT {VIS}")
        e_sem = esperado("true") - e_vis - e_ocu
        num = lambda t: int(t.replace(".", ""))  # noqa: E731
        import re as _re
        det = page.inner_text("#total-det")
        nums = [num(x) for x in _re.findall(r"[\d.]+", det)]
        RUINS = "['fora_do_municipio','fora_brasil_lat_eh_lon','fora_brasil_duas_latitudes','fora_brasil_outros','magnitude_impossivel','invertida','lat_igual_lon']"
        ruins_vis = page.evaluate(f"window.__mapa.queryRenderedFeatures({{layers:['pontos']}}).filter(f => {RUINS}.includes(f.properties.QUALIDADE_COORD)).length")
        ruins_vis += page.evaluate(f"(() => {{ const ls = {JS_PB}; return ls.length ? window.__mapa.queryRenderedFeatures({{layers: ls}}).filter(f => f.properties.VIS === 0).length : 0; }})()")
        ok("seletor 'ocultar fora do município' ligado por padrão",
           page.is_checked("#f-ocultar-fora") and nums == [e_vis, e_ocu, e_sem] and ruins_vis == 0,
           f"tela={nums} parquet={[e_vis, e_ocu, e_sem]} pontos ruins visíveis={ruins_vis}")
        page.click("label.switch")
        esperar_mapa(page)
        det2 = [num(x) for x in _re.findall(r"[\d.]+", page.inner_text("#total-det"))]
        ruins_vis2 = page.evaluate(f"window.__mapa.queryRenderedFeatures({{layers:['pontos']}}).filter(f => {RUINS}.includes(f.properties.QUALIDADE_COORD)).length")
        ruins_vis2 += page.evaluate(f"(() => {{ const ls = {JS_PB}; return ls.length ? window.__mapa.queryRenderedFeatures({{layers: ls}}).filter(f => f.properties.VIS === 0).length : 0; }})()")
        ok("desligar o seletor mostra os pontos fora do município",
           not page.is_checked("#f-ocultar-fora") and det2 == [e_vis + e_ocu, e_sem] and ruins_vis2 > 0,
           f"tela={det2} parquet={[e_vis + e_ocu, e_sem]} pontos fora visíveis={ruins_vis2}")
        page.click("label.switch")
        esperar_mapa(page)

        # 1d. Escala: desbaste por pixel até z8, tiles completos a partir de z9; totalizador inalterado
        tot_antes = page.inner_text("#total-det")
        esc = {}
        for z in (5, 7, 10):
            page.evaluate(f"window.__mapa.jumpTo({{center: [-39.6, -4.6], zoom: {z}}})")
            page.wait_for_timeout(400)
            esperar_mapa(page)
            pb = page.evaluate(f"(() => {{ const ls = {JS_PB}; return ls.length ? window.__mapa.queryRenderedFeatures({{layers: ls}}).length : 0; }})()")
            esc[z] = (pb, page.evaluate("window.__mapa.queryRenderedFeatures({layers:['pontos']}).length"))
        ok("escala: pontos por pixel em z5/z7, tiles completos em z10, totalizador inalterado",
           esc[5][0] > 0 and esc[5][1] == 0 and esc[7][0] > 0 and esc[7][1] == 0 and esc[10][1] > 0 and esc[10][0] == 0
           and page.inner_text("#total-det") == tot_antes, f"(por pixel, completos) por zoom={esc}")
        page.evaluate("window.__mapa.jumpTo({center: [-48, -14], zoom: 3.3})")
        esperar_mapa(page)

        # 2. Satélite -> mapa -> satélite
        vis = lambda: page.evaluate("window.__mapa.getLayoutProperty('satelite','visibility')")  # noqa: E731
        ok("satélite é o padrão", vis() == "visible")
        page.click("#base button[data-base=mapa]")
        page.wait_for_timeout(300)
        ok("troca para mapa", vis() == "none" and page.evaluate(
            "window.__mapa.getStyle().layers.filter(l=>l.type==='fill' && (l.layout||{}).visibility!=='none').length") > 0)
        page.click("#base button[data-base=satelite]")
        page.wait_for_timeout(300)
        ok("volta para satélite", vis() == "visible")

        # 3. Filtro UF=CE + ano 2014
        page.select_option("#f-uf", "CE")
        page.click('label:has(input[name="tempo"][value="ano"])')
        page.select_option("#tempo-ano", "2014")
        page.wait_for_timeout(300)
        e = esperado(f"SG_UF='CE' AND year({REF})=2014")
        ok("totalizador UF=CE, ano 2014", total_tela(page) == e, f"tela={total_tela(page)} parquet={e}")
        page.click("#btn-limpar")
        page.wait_for_timeout(300)

        # 4. Município (busca) + só modelo 1 + mês 2013-06
        page.fill("#busca-municipio", mun_nome[:5])
        page.wait_for_selector("#lista-municipios li")
        page.fill("#busca-municipio", mun_nome)
        page.wait_for_timeout(200)
        page.keyboard.press("Enter")
        page.click("#mod-nenhum")
        page.check('#lista-modelos label[data-cod="1"] input')
        page.click('label:has(input[name="tempo"][value="mes"])')
        page.fill("#tempo-mes", mes)
        page.dispatch_event("#tempo-mes", "change")
        page.wait_for_timeout(300)
        e = esperado(f"CO_IBGE='{mun_cod}' AND NU_MODELO_TECNOLOGIA='1' AND strftime({REF}, '%Y-%m')='{mes}'")
        ok(f"totalizador município+modelo 1+mês {mes}", total_tela(page) == e, f"tela={total_tela(page)} parquet={e}")
        # contorno do município (IBGE)
        page.wait_for_function("window.__mapa.querySourceFeatures('limite').length > 0", timeout=30000)
        ok("contorno do município carregado", True)
        page.click('label:has(input[name="tempo"][value="todos"])')
        page.click("#mod-todos")
        esperar_mapa(page)

        # 5. Clique num ponto -> ficha
        xy = page.evaluate("""(() => { const m = window.__mapa;
            const fs = m.queryRenderedFeatures({layers:['pontos','pontos-amostra']});
            const c = m.getCanvas().getBoundingClientRect();
            for (const f of fs) { const p = m.project(f.geometry.coordinates);
              if (p.x > 420 && p.x < c.width - 380 && p.y > 80 && p.y < c.height - 120) return [p.x, p.y]; }
            return null; })()""")
        if xy:
            page.mouse.click(xy[0], xy[1])
            page.wait_for_timeout(500)
        visivel = page.is_visible("#ficha")
        txt = page.inner_text("#ficha") if visivel else ""
        proibidos = any(k in txt for k in ("CPF", "NIS ")) and "não inclui nome, CPF" not in txt
        ok("clique abre a ficha", visivel and "Coordenada:" in txt and not proibidos)

        # 6. Cor por modelo + legenda
        page.click('label:has(input[name="cor"][value="modelo"])')
        page.wait_for_timeout(300)
        cor = page.evaluate("window.__mapa.getPaintProperty('pontos','circle-color')")
        ok("cor por modelo", isinstance(cor, list) and cor[0] == "match" and page.is_visible("#legenda"))
        if args.capturas:
            page.screenshot(path=str(capt / "02_filtro_ficha.png"))

        # 7. Parceria (instrumento) e contrato, em duas camadas
        page.click("#btn-limpar")
        page.click("summary:has-text('Parceria')")
        ok("contrato bloqueado sem parceria", page.is_disabled("#f-contrato"))
        rotulos = page.evaluate("[...document.querySelectorAll('#f-parceria option')].slice(1).map(o => o.textContent)")
        anos = [int(r.split(" - ")[0]) for r in rotulos]
        ok("parcerias do mais recente ao mais antigo", anos == sorted(anos, reverse=True) and len(set(rotulos)) == len(rotulos),
           f"{len(rotulos)} parcerias")
        # aproxima na UF da parceria: em zoom nacional os tiles trazem só uma amostra
        ver_uf = lambda uf: page.evaluate(f"(() => {{ const u = window.__app.resumo.ufs.find(x => x.sigla === '{uf}'); window.__mapa.fitBounds(u.bbox, {{duration: 0}}); }})()")  # noqa: E731
        # pontos completos (z9+ e amostra) e pontos de zoom baixo (só têm CT = índice do contrato no resumo)
        props_js = """(() => { const m = window.__mapa, R = window.__app.resumo;
          const ids = m.getStyle().layers.map(l => l.id).filter(id => ['pontos', 'pontos-amostra'].includes(id) || id.startsWith('pb-z'));
          return m.queryRenderedFeatures({layers: ids}).map(f => { const p = f.properties;
            if (p.CT != null) { const c = R.contratos[p.CT]; return [c.parceira, c.contrato + '|' + c.executora]; }
            return [p.SG_ENTIDADE_PARCEIRA, p.CONTRATO + '|' + p.SG_ENTIDADE_EXECUTORA]; }); })()"""
        ip = page.evaluate(f"window.__app.resumo.parcerias.findIndex(p => p.ano === {ano_pc} && p.numero === '{nu_pc}')")
        page.select_option("#f-parceria", str(ip))
        page.wait_for_timeout(300)
        n_ops = page.evaluate("document.querySelectorAll('#f-contrato option').length")
        ok("contratos só da parceria", not page.is_disabled("#f-contrato") and n_ops == len(contratos_pc) + 1,
           f"opções={n_ops - 1} parquet={len(contratos_pc)}")
        e = esperado(W_PC)
        ok("totalizador parceria", total_tela(page) == e, f"tela={total_tela(page)} parquet={e}")
        # zoom nacional: os pontos de zoom baixo (1 por pixel) também filtram pela parceria (atributo CT)
        page.evaluate("window.__mapa.jumpTo({center: [-42, -9], zoom: 4.5})")
        esperar_mapa(page)
        cts = page.evaluate("window.__mapa.queryRenderedFeatures({layers: window.__mapa.getStyle().layers"
                            ".filter(l => l.id.startsWith('pb-z')).map(l => l.id)}).map(f => f.properties.CT)")
        lista = page.evaluate(f"window.__app.resumo.parcerias[{ip}].contratos")
        ok("zoom baixo mostra os pontos da parceria", len(cts) > 50 and all(c in lista for c in cts),
           f"{len(cts)} pontos em z4,5; {len(set(cts))} de {len(lista)} contratos")
        ver_uf(uf_pc); esperar_mapa(page)
        props = page.evaluate(props_js)
        ok("mapa filtra por parceria", len(props) > 0 and all(pa == parc and k in contratos_pc for pa, k in props),
           f"{len(props)} pontos renderizados")
        idx = page.evaluate(f"window.__app.resumo.contratos.findIndex(c => c.contrato==='{ct}' && c.executora==='{exe}' && c.parceira==='{parc}')")
        page.select_option("#f-contrato", str(idx))
        page.wait_for_timeout(300)
        e = esperado(f"{W_PC} AND NU_CONTRATO || '/' || ANO_CONTRATO='{ct}' AND SG_ENTIDADE_EXECUTORA='{exe}'")
        ok("totalizador parceria+contrato", total_tela(page) == e, f"tela={total_tela(page)} parquet={e}")
        ver_uf(uf_ct); esperar_mapa(page)
        props = page.evaluate(props_js)
        ok("mapa filtra por contrato", len(props) > 0 and all(pa == parc and k == f"{ct}|{exe}" for pa, k in props),
           f"{len(props)} pontos renderizados")
        if args.capturas:
            page.screenshot(path=str(capt / "05_filtro_parceria_contrato.png"))
        ip = page.evaluate(f"window.__app.resumo.parcerias.findIndex(p => p.ano === {ano_um} && p.numero === '{nu_um}')")
        page.select_option("#f-parceria", str(ip))
        page.wait_for_timeout(300)
        e = esperado(f"ANO_INSTRUMENTO={ano_um} AND NU_INSTRUMENTO='{nu_um}'")
        ok("parceria com 1 contrato já selecionado", page.is_disabled("#f-contrato")
           and page.evaluate("document.querySelectorAll('#f-contrato option').length") == 1 and total_tela(page) == e,
           f"tela={total_tela(page)} parquet={e}")

        # 8. Área da comunidade
        page.click("#btn-limpar")
        page.click('label:has(input[name="cor"][value="unica"])')
        esperar_mapa(page)
        casos = [("1506807", "LAGO CENTRAL", "03_area_comunidade_lago_central.png", True),
                 ("2301208", "CANINHAS", None, True),
                 ("2933307", "CABECEIRA DO JIBOIA", None, True),
                 ("2603801", "SITIO VARZEA DO CHAPEU", "03b_area_comunidade_ponto_distante.png", False)]
        for cod, nome, arq, todos in casos:
            escolher_comunidade(page, cod, nome)
            r = page.evaluate(JS_DENTRO)
            if not r:
                ok(f"área {nome}", False, "sem área")
                continue
            pr = r["props"]
            tot = total_tela(page)
            cond = tot == pr["n_total"] and r["fora"] == 0 and r["ok"] > 0 and r["nDescFiltro"] == pr["n_descartados"] and "Área estimada" in r["info"]
            if todos:
                cond = cond and pr["n_descartados"] == 0 and r["ok"] == pr["n_na_area"]
            det = (f"{pr['n_na_area']} de {pr['n_total']} na área, {pr['n_descartados']} descartado(s), "
                   f"{pr['area_km2']} km²; totalizador={tot}; pontos visíveis dentro={r['ok']} fora={r['fora']}")
            if not todos:  # afasta para ver o ponto distante (cinza)
                page.click("#ver-descartados")
                page.wait_for_timeout(2500)
                esperar_mapa(page)
                page.wait_for_timeout(1500)
                esperar_mapa(page)
                r2 = page.evaluate("new Set(window.__mapa.queryRenderedFeatures({layers:['descartados']}).map(f=>f.properties.id)).size")
                cond = cond and r2 == pr["n_descartados"]
                det += f"; descartado(s) visível(is) em cinza={r2}"
            ok(f"área da comunidade {nome}", cond, det)
            if args.capturas and arq:
                page.screenshot(path=str(capt / arq))
        # mapa de calor como alternativa
        page.check("#f-calor")
        page.wait_for_timeout(300)
        ok("mapa de calor alternativo", page.evaluate("window.__mapa.getLayoutProperty('calor','visibility')") == "visible")
        page.uncheck("#f-area")
        page.wait_for_timeout(300)
        ok("desligar área", page.evaluate("window.__mapa.querySourceFeatures('area').length") == 0)
        # Regressão: com município selecionado (modo amostra em zoom baixo), aproximar não pode reaproveitar
        # tiles de zoom baixo (precisão reduzida, grade de ~1,2 km). Mede posições distintas logo após o salto.
        page.click("#btn-limpar") if not page.is_disabled("#btn-limpar") else None
        page.evaluate("window.__app.selecionarMunicipio(window.__app.munPorCod['2805505'])")
        page.wait_for_timeout(1200)
        page.evaluate("window.__mapa.jumpTo({center: [-38.0, -10.73], zoom: 8.5})")
        esperar_mapa(page)
        # rede lenta: os tiles do z13 demoram e o mapa mostra provisoriamente o que já tem
        cdp = page.context.new_cdp_session(page)
        cdp.send("Network.enable")
        cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 4000, "downloadThroughput": 50000, "uploadThroughput": 50000})
        page.evaluate("window.__mapa.jumpTo({center: [-38.05, -10.72], zoom: 13})")
        page.wait_for_timeout(1500)
        amostras = []
        for _ in range(3):
            amostras.append(page.evaluate("""(() => { const fs = window.__mapa.queryRenderedFeatures({layers: ['pontos', 'pontos-amostra'].filter(l => window.__mapa.getLayer(l))});
                const pos = new Set(fs.map(f => f.geometry.coordinates.map(v => v.toFixed(4)).join(',')));
                return [fs.length, pos.size]; })()"""))
            page.wait_for_timeout(250)
        cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 0, "downloadThroughput": -1, "uploadThroughput": -1})
        grade = [a for a in amostras if a[0] >= 10 and a[1] < 0.6 * a[0]]
        ok("sem grade geométrica ao aproximar com rede lenta (Poço Verde-SE, z8,5 → z13)", not grade, f"(pontos, posições distintas)={amostras}")
        page.click("#btn-limpar")
        esperar_mapa(page)

        # Layout: mapa e painel ocupam 100% da altura, topo do painel visível, página não rola
        JS_LAYOUT = """(() => { const H = innerHeight, c = window.__mapa.getCanvas().getBoundingClientRect(),
            p = document.getElementById('painel').getBoundingClientRect(),
            l = document.getElementById('logo-barra').getBoundingClientRect(),
            t = document.getElementById('total-num').getBoundingClientRect();
            return {H, canvas: [Math.round(c.top), Math.round(c.bottom)], painel: [Math.round(p.top), Math.round(p.bottom)],
                    logo: Math.round(l.top), total: Math.round(t.top), doc: document.documentElement.scrollHeight, scrollY}; })()"""
        def layout_ok(r):
            return (r["canvas"] == [0, r["H"]] and r["painel"] == [0, r["H"]] and 0 <= r["logo"] < 40
                    and 0 < r["total"] < 200 and r["doc"] == r["H"] and r["scrollY"] == 0)
        falhas_layout = []
        for (w, h, dpr) in [(1920, 1080, 2), (2560, 1440, 1), (3840, 2160, 1), (1536, 864, 1.25), (2400, 1350, 0.8)]:
            pl = nav.new_page(viewport={"width": w, "height": h}, device_scale_factor=dpr)
            pl.goto(args.url, wait_until="load")
            pl.wait_for_function("window.__app !== undefined && window.__mapa.loaded()", timeout=90000)
            pl.wait_for_timeout(800)
            # interações que antes rolavam a página: clicar em opções e focar o seletor
            pl.click('label:has(input[name="cor"][value="modelo"])')
            pl.focus("#f-ocultar-fora")
            pl.keyboard.press("Tab")
            pl.wait_for_timeout(300)
            r = pl.evaluate(JS_LAYOUT)
            if not layout_ok(r):
                falhas_layout.append(f"{w}x{h}@{dpr}: {r}")
            pl.set_viewport_size({"width": int(w * 0.6), "height": int(h * 0.7)}); pl.wait_for_timeout(600)
            pl.set_viewport_size({"width": w, "height": h}); pl.wait_for_timeout(800)
            r = pl.evaluate(JS_LAYOUT)
            if not layout_ok(r):
                falhas_layout.append(f"{w}x{h}@{dpr} após redimensionar: {r}")
            pl.close()
        ok("layout: mapa e painel com 100% da altura, topo visível, sem rolagem da página (5 resoluções + resize)",
           not falhas_layout, "; ".join(falhas_layout)[:400])

        # Janela estreita (retrato): visão inicial continua no Brasil
        pg2 = nav.new_page(viewport={"width": 1074, "height": 2000})
        pg2.goto(args.url, wait_until="load")
        pg2.wait_for_function("window.__app !== undefined && window.__mapa.loaded()", timeout=60000)
        pg2.wait_for_timeout(1500)
        c2 = pg2.evaluate("(() => { const m = window.__mapa, p = document.getElementById('painel').offsetWidth;"
                          " const w = m.getContainer().clientWidth, h = m.getContainer().clientHeight;"
                          " return m.unproject([(p + w) / 2, h / 2]).toArray(); })()")
        ok("janela 1074x2000: Brasil no centro da área visível", -60 <= c2[0] <= -38 and -22 <= c2[1] <= 2, f"centro útil={c2[0]:.1f},{c2[1]:.1f}")
        pg2.close()
        nav.close()
    if rede:
        print(f"(info) requisições de rede que falharam, por servidor: {sorted(set(rede))} ({len(rede)})")

    ok("sem erros no console", not erros, f"{len(erros)} erros" + (": " + " | ".join(erros[:3]) if erros else ""))
    falhas = [r for r in resultados if not r[1]]
    print(f"\n{len(resultados) - len(falhas)}/{len(resultados)} verificações OK")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
