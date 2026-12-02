# Pendências para aprovação do MDS (marca Programa Cisternas)

O manual de marca (`dados/referencias/CISTERNAS_Manual_de_Marca.pdf`, p. 15) pede que as peças finalizadas sejam enviadas para avaliação e aprovação da equipe de publicidade do MDS, pelo e-mail **marcas@cidadania.gov.br**, em PDF ou JPG, antes da publicação.

| # | Item | Situação | Referência no manual |
|---|---|---|---|
| 1 | **Logo sobre o mapa (centro inferior):** arte oficial na **versão negativa (branca), sem box**, aplicada direto sobre a imagem de satélite. Ganhou um **contorno cinza** (#6b6b6b, cerca de 2–3 px, feito por filtro SVG de dilatação atrás dos traços) só para dar legibilidade. O desenho, as cores e as proporções da marca não foram alterados. Arquivo: `site/img/cisternas_negativa_contorno.svg`, com 52 px de altura; a marca fica com cerca de 153 px de largura, acima do mínimo de 132 px. | **Decisão do usuário (2026-12-02), tomada ciente das restrições do manual.** Precisa ser submetida ao MDS. A versão anterior (texto simples) foi descartada. | **p. 8**: a negativa é para "fundo colorido escuro". **p. 9**: sobre fundos instáveis (fotos/imagens), "utilizar apenas a versão com o box branco". **p. 11**: "Não é permitido qualquer arranjo estrutural ou cromático" fora do manual; não usar sombra nem tipografia *outline*. |
| 2 | Marca colorida no topo da barra lateral (fundo branco, cerca de 138 px de largura, área de proteção X = altura do "C") | Conforme o manual | p. 4–6 |
| 3 | Alternativa já pronta e conforme o manual: a versão com box branco (`site/img/cisternas_colorida_box.svg`). Para usá-la, deixe `textoMapa: ""` em `site/config.js`. | Disponível | p. 9 |

Captura atual: `docs/capturas/04_logos.png`.
