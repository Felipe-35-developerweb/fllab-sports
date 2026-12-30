# Coletor automático — F·L LAB Football

Atualiza os resultados do site sozinho, de hora a hora, sem chaves de API.

## Como funciona

1. `.github/workflows/coletor.yml` corre de hora a hora no GitHub Actions
   (e pode ser lançado à mão em **Actions > Coletor F·L LAB Football >
   Run workflow**).
2. `coletor/coletar.py` (Python 3, só biblioteca padrão) pede aos endpoints
   públicos da ESPN os jogos de ontem/hoje/amanhã e as tabelas de 23
   competições de futebol, mais classificação/jogos da NBA e
   classificação final da Fórmula 1, normaliza tudo e escreve `dados.json` na raiz do repo.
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

- **Lê do coletor:** Hoje (jogos do dia), tabelas e tabelas por grupos
  (Libertadores, Sul-Americana, Liga das Nações), artilharia e
  assistências top 10 em 22 competições, jogos ontem–amanhã em cada aba
  com slug, classificação/jogos da NBA e classificação completa da F1.
- **Continua manual e datado:** capa, Blog, Mercado, Podcast, líderes
  individuais da NBA (o statistics da ESPN não os devolve), artilharia
  da Copa do Brasil, da Taça de Portugal e da Taça da Liga (sem slug
  ESPN confirmado ou com cobertura parcial — ver abaixo).

## Limites e termos (honesto)

- Os endpoints da ESPN usados são públicos e não pedem chave, mas não são
  uma API oficial documentada para terceiros: podem mudar ou fechar sem
  aviso. O fallback manual existe exatamente para isso.
- Só recolhemos texto: nomes, placares, horários e tabelas. **Não**
  descarregamos emblemas/crests nem fotos — esses têm direitos próprios.
- Frequência de hora a hora é leve para a fonte e suficiente para o site;
  não é um placar ao vivo segundo a segundo.

## Próximos passos possíveis

- Fonte alternativa football-data.org: precisaria de chave gratuita em
  **Settings > Secrets and variables > Actions** (nunca no código).
- Slugs ESPN da Copa do Brasil e da Taça da Liga por confirmar (testados
  a 27/12 e 29/12/2026: HTTP 400 em scoreboard/standings/statistics).

## Atualização 28/12/2026
- Tabelas ganham `gf`, `ga`, `sg`.
- Novo endpoint `statistics`: `artilharia` e `assistencias` (top 10: jogador, equipa, valor, jogos) nas 11 ligas/competições europeias + Brasileirão. Falha parcial devolve null sem deitar o resto.

## Atualização 29/12/2026 (noite) — auditoria e preenchimento
- `statistics` testado nas 23 competições: todas respondem 200 com líderes reais. Artilharia/assistências automáticas sobem de 11 para 22 competições (entram Libertadores, Sul-Americana, Intercontinental, FA Cup, Carabao, Copa del Rey, Coppa Italia, DFB-Pokal, Coupe de France, Liga das Nações e Data FIFA/amistosos). Exceção: Taça de Portugal — cobertura ESPN parcial (só Benfica–Tondela dos oitavos), por isso fica em `SEM_STATS` e a artilharia entra manual/datada (FotMob) no index.
- Líderes com valor 0 são filtrados (copas curtas tinham cauda de zeros no top 10).
- Novas competições no coletor: `uefa.nations` (Liga das Nações) e `fifa.friendly` (Data FIFA), ambas com statistics e jogos.
- Tabelas por grupos: novo campo `tabela_grupos` (Libertadores 8 grupos, Sul-Americana 8, Liga das Nações 14).
- NBA: novo bloco `nba` (classificação por conferência ordenada por playoffSeed + jogos ontem–amanhã). F1: novo bloco `f1` (pilotos 25 + construtores 11, rank/pontos). Falha de NBA/F1 vai para `erros` sem deitar o futebol abaixo.
- Teste local 29/12 20:10 Lisboa: 23 competições, 16 jogos, 0 erros; NBA Celtics 24-8 / Spurs 28-6 no topo; F1 Antonelli 442, Mercedes 736.
