# Publicar no Cloudflare Pages

Como o site fica no Cloudflare Pages (`*.pages.dev`), com os dados servidos do R2 pelo mesmo domínio.

## Como funciona

| Parte | Onde fica | Como chega ao navegador |
|---|---|---|
| Páginas, JS, CSS, logos (`site/`) | Cloudflare Pages (montado em `_site/` por `montar_site.sh`) | arquivos estáticos do Pages (grátis e sem limite de requisições) |
| Dados (`tiles/`, `data/`) | bucket R2 (enviados por `pipeline/06_publicar_r2.py`, como hoje) | `https://<projeto>.pages.dev/dados/<chave>`, pela Pages Function `functions/dados/[[caminho]].js`, que lê o bucket pelo binding `DADOS` |

Por que os dados não vão para o próprio Pages: o Pages aceita no máximo 25 MiB por arquivo e 20.000 arquivos no plano grátis, e o `cisternas.pmtiles` tem cerca de 360 MB.

O `site/config.js` escolhe a origem dos dados pelo endereço:

- `localhost`: pastas locais `./tiles` e `./data` (como antes);
- `*.github.io`: URL pública `r2.dev` do bucket (`DADOS_R2_PUBLICO`), para o GitHub Pages continuar funcionando durante a transição;
- qualquer outro endereço (`*.pages.dev` ou domínio próprio do Pages): `/dados` (`DADOS_PAGES`).

A função atende `Range` (PMTiles), `HEAD`, `ETag`/`304` e repassa o `Content-Type` e o `Cache-Control` gravados no upload. A query `?v=` é ignorada na busca da chave, e qualquer prefixo de chave funciona (por exemplo, versões mensais em pastas próprias no bucket).

## Limite a observar

Cada requisição a `/dados/*` executa a função, e no plano grátis o Cloudflare permite **100.000 execuções por dia** (zera à meia-noite UTC; as páginas estáticas não contam). Uma visita ao mapa faz algumas dezenas a poucas centenas de requisições de tiles. Isso basta para piloto e homologação. Para o lançamento público há duas saídas:

1. **Domínio próprio no bucket R2** (recomendado): com um domínio cadastrado como zona na mesma conta Cloudflare, ligue `dados.<domínio>` ao bucket (R2 > bucket > Settings > Custom Domains). Não há limite diário de requisições, os arquivos ficam em cache na borda e sai do `r2.dev`, que a Cloudflare diz não ser para produção. Depois troque `DADOS_PAGES` (e `DADOS_R2_PUBLICO`) no `config.js` por `https://dados.<domínio>` e aplique o CORS de `pipeline/r2/cors.json` incluindo a origem do site.
2. **Workers Paid** (US$ 5/mês): remove o limite diário da função.

## Passo a passo na conta Cloudflare (integração com o GitHub)

1. Painel Cloudflare > **Workers & Pages** > **Create** > aba **Pages** > **Connect to Git**.
2. Autorize o app do Cloudflare no GitHub, de preferência só para o repositório `CleytonDM/Geo-Cisternas`.
3. Escolha o repositório e preencha:
   - **Project name:** `geo-cisternas` (vira `geo-cisternas.pages.dev`; se já estiver em uso, escolha outro nome e troque `name` no `wrangler.toml`);
   - **Production branch:** `main`;
   - **Framework preset:** None;
   - **Build command:** `bash montar_site.sh`;
   - **Build output directory:** `_site`.
4. **Save and Deploy**. O `wrangler.toml` da raiz já declara o binding `DADOS` para o bucket `geo-cisternas`; se o seu bucket tem outro nome (o `R2_BUCKET` do `.env`), corrija `bucket_name` antes. Confira em **Settings > Bindings** que aparece `DADOS → R2 bucket`.
5. Teste: `https://geo-cisternas.pages.dev/dados/data/resumo.json` deve baixar o JSON, e o mapa deve abrir com pontos e totalizador.

Daí em diante, cada push na `main` publica sozinho, e cada outra branch ganha um endereço de prévia (`<branch>.geo-cisternas.pages.dev`). A atualização de dados continua igual: rodar o pipeline e o `06_publicar_r2.py`.

## Alternativa: envio direto pelo wrangler (sem ligar o GitHub)

```powershell
npx wrangler login
```

```powershell
bash montar_site.sh
```

```powershell
npx wrangler pages deploy
```

O primeiro `deploy` cria o projeto a partir do `wrangler.toml`. Atenção: um projeto criado por envio direto **não pode** ser ligado ao Git depois; seria preciso criar outro projeto.

## Teste local da função

```powershell
npx wrangler r2 object put geo-cisternas/data/resumo.json --file site/data/resumo.json --content-type "application/json; charset=utf-8" --local
```

```powershell
bash montar_site.sh; npx wrangler pages dev --port 8788
```

Depois abra `http://localhost:8788/dados/data/resumo.json`. O R2 local (pasta `.wrangler/`, fora do Git) começa vazio.

## Desligar o GitHub Pages

Quando o Pages estiver validado, apague `.github/workflows/pages.yml` e desative em GitHub > Settings > Pages. Só então dá para tirar `cleytondm.github.io` do CORS e, se não houver domínio próprio no R2, desligar o acesso público `r2.dev` do bucket.
