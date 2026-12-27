# Coletor automático — F·L LAB Football

Atualiza os resultados do site sozinho, de hora a hora, sem chaves de API.

## Como funciona

1. `.github/workflows/coletor.yml` corre de hora a hora no GitHub Actions
   (e pode ser lançado à mão em **Actions > Coletor F·L LAB Football >
   Run workflow**).
2. `coletor/coletar.py` (Python 3, só biblioteca padrão) pede aos endpoints
   públicos da ESPN os jogos de ontem/hoje/amanhã e as tabelas de 21
   competições, normaliza tudo e escreve `dados.json` na raiz do repo.
3. O workflow faz commit de `dados.json` só se mudou. O GitHub Pages
   republica e a secção **Hoje** do site passa a mostrar os jogos do dia
   vindos do coletor, com carimbo "atualizado às HH:MM (Lisboa)".
4. Se `dados.json` faltar, falhar ou não tiver jogos de hoje, o site
   mostra o conteúdo manual que já lá estava. Nunca fica página em branco.
   Se todas as competições falharem numa corrida, o coletor não escreve
   nada — os dados bons anteriores ficam.

## Como ativar no GitHub (uma vez)

Subir para o repositório `fllab-sports`, mantendo as pastas:

- `index.html` (atualizado, já lê `dados.json`)
- `dados.json` (primeira recolha, já gerada)
- `coletor/coletar.py` e `coletor/README.md`
- `.github/workflows/coletor.yml`

Pelo navegador: **Add file > Upload files** aceita arrastar as pastas.
Depois, em **Actions**, confirmar que o workflow "Coletor F·L LAB
Football" aparece e lançar uma vez com **Run workflow** para testar.
A partir daí corre sozinho de hora a hora.

## O que o site lê do coletor (e o que continua manual)

- **Lê do coletor:** secção Hoje — jogos do dia agrupados por competição,
  com estado (hora / ao vivo / intervalo / Fim).
- **Continua manual:** tabelas das ligas, capa, Blog, Mercado, Podcast,
  NBA e F1. As tabelas vêm no `dados.json`, mas os nomes das equipas da
  ESPN divergem dos nomes curtos do site ("Manchester United" vs
  "Man. United"), por isso ligar as tabelas ao coletor fica para uma
  fase com mapa de nomes testado — sem risco de trocar equipas.

## Limites e termos (honesto)

- Os endpoints da ESPN usados são públicos e não pedem chave, mas não são
  uma API oficial documentada para terceiros: podem mudar ou fechar sem
  aviso. O fallback manual existe exatamente para isso.
- Só recolhemos texto: nomes, placares, horários e tabelas. **Não**
  descarregamos emblemas/crests nem fotos — esses têm direitos próprios.
- Frequência de hora a hora é leve para a fonte e suficiente para o site;
  não é um placar ao vivo segundo a segundo.

## Próximos passos possíveis

- Mapa de nomes ESPN → nomes do site para as tabelas atualizarem sozinhas.
- NBA/F1 automáticos (ficam manuais por agora).
- Fonte alternativa football-data.org: precisaria de chave gratuita em
  **Settings > Secrets and variables > Actions** (nunca no código).
- Slug da Copa do Brasil na ESPN por confirmar (o testado devolveu 400).
