# Coloque aqui o CSV bruto das cisternas

**Arquivo esperado:** CSV com 43 campos e cerca de 1,4 milhão de linhas.

**ATENÇÃO, dados pessoais (LGPD).** Este arquivo tem nome, CPF e endereço dos
beneficiários. Ele:

- não vai para o Git (bloqueado pelo `.gitignore`);
- não vai para o site público;
- não deve ser enviado por e-mail nem compartilhado fora do MDS.

## Ao colocar o arquivo

1. Mantenha o nome original e acrescente a data de extração, por exemplo
   `cisternas_2026-12-02.csv`. Não sobrescreva extrações antigas.
2. Se possível, informe em `docs/` (ou no chat do projeto):
   - separador (`;` ou `,`) e codificação (UTF-8 ou Latin-1);
   - de qual sistema e em que data foi extraído;
   - se existe dicionário de dados dos 43 campos.

Não abra e salve o arquivo no Excel: ele corta em 1.048.576 linhas e pode alterar
CPF, códigos IBGE e coordenadas.
