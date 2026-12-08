// Pages Function: serve os dados públicos do site (tiles PMTiles, resumo, cubo, áreas, unidades)
// direto do bucket R2, pelo binding DADOS (ver wrangler.toml), no mesmo domínio do site.
// URL:  /dados/<chave no bucket>   ex.: /dados/tiles/cisternas.pmtiles, /dados/data/resumo.json
// Atende GET e HEAD, requisições HTTP Range (necessárias ao PMTiles) e cabeçalhos condicionais
// (If-None-Match/If-Modified-Since → 304). A query string (?v=...) é ignorada na busca da chave,
// então a versão no config.js só serve para furar o cache do navegador.
// Qualquer prefixo de chave funciona (ex.: versões mensais em pastas próprias no bucket).

export async function onRequest({ request, env, params }) {
  if (request.method !== "GET" && request.method !== "HEAD") {
    return new Response("Método não permitido", { status: 405, headers: { Allow: "GET, HEAD" } });
  }
  const partes = Array.isArray(params.caminho) ? params.caminho : [params.caminho].filter(Boolean);
  const chave = partes.map(decodeURIComponent).join("/");
  if (!chave || partes.some((p) => p === ".." || p === ".")) {
    return new Response("Não encontrado", { status: 404 });
  }

  const obj = request.method === "HEAD"
    ? await env.DADOS.head(chave)
    : await env.DADOS.get(chave, { range: request.headers, onlyIf: request.headers });
  if (obj === null) return new Response("Não encontrado", { status: 404 });

  const h = new Headers();
  obj.writeHttpMetadata(h); // Content-Type, Cache-Control etc. gravados pelo 06_publicar_r2.py
  h.set("ETag", obj.httpEtag);
  h.set("Last-Modified", obj.uploaded.toUTCString());
  h.set("Accept-Ranges", "bytes");

  if (request.method === "HEAD") {
    h.set("Content-Length", String(obj.size));
    return new Response(null, { status: 200, headers: h });
  }

  // GET com pré-condição não atendida: o R2 devolve o objeto sem corpo.
  if (!("body" in obj)) {
    const condicional = request.headers.has("if-none-match") || request.headers.has("if-modified-since");
    return new Response(null, { status: condicional ? 304 : 412, headers: h });
  }

  if (request.headers.has("range") && obj.range) {
    let { offset, length, suffix } = obj.range;
    if (suffix !== undefined) {
      offset = Math.max(obj.size - suffix, 0);
      length = obj.size - offset;
    }
    offset = offset ?? 0;
    length = length ?? obj.size - offset;
    h.set("Content-Range", `bytes ${offset}-${offset + length - 1}/${obj.size}`);
    h.set("Content-Length", String(length));
    return new Response(obj.body, { status: 206, headers: h });
  }

  h.set("Content-Length", String(obj.size));
  return new Response(obj.body, { status: 200, headers: h });
}
