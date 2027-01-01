#!/usr/bin/env python3
"""Coletor automático do F·L LAB Football.

Recolhe resultados e tabelas dos endpoints públicos da ESPN e gera
dados.json na raiz do repositório. Só biblioteca padrão do Python 3.

Regras de segurança dos dados:
- Falha numa competição não deita o resto abaixo (vai para "erros").
- Se TUDO falhar, não escreve nada e sai com código != 0, para nunca
  apagar dados bons com um vazio total.
- Sem chaves de API: os endpoints ESPN usados são públicos. Se um dia
  entrar uma fonte com chave (ex.: football-data.org), a chave vive em
  GitHub Secrets e é lida de variável de ambiente — nunca no código.
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    LISBOA = ZoneInfo("Europe/Lisbon")
except Exception:  # pragma: no cover
    LISBOA = timezone.utc

BASE_SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard"
BASE_STANDINGS = "https://site.api.espn.com/apis/v2/sports/soccer/{slug}/standings"
BASE_STATS = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/statistics"
# Artilharia/assistências: endpoint statistics testado a 29/12/2026 nas 23
# competições abaixo — todas respondem 200 com líderes reais, EXCETO a Taça
# de Portugal, cuja cobertura ESPN é parcial (só o Benfica–Tondela dos
# oitavos; o topo "Pavlidis 2" esconde marcadores de rondas anteriores).
# Para a Taça, a artilharia entra manual e datada no index.html (FotMob).
SEM_STATS = {"por.taca.portugal"}

# slug ESPN -> nome para mostrar no site (pt-BR, como o resto da página)
COMPETICOES = [
    ("eng.1", "Premier League"),
    ("esp.1", "La Liga"),
    ("ita.1", "Serie A"),
    ("ger.1", "Bundesliga"),
    ("fra.1", "Ligue 1"),
    ("ned.1", "Eredivisie"),
    ("por.1", "Liga Portugal"),
    ("ksa.1", "Liga Saudita"),  # testado 1/1/2027: scoreboard/standings/statistics 200
    ("bra.1", "Brasileirão"),
    ("uefa.champions", "Champions League"),
    ("uefa.europa", "Europa League"),
    ("uefa.europa.conf", "Conference League"),
    ("conmebol.libertadores", "Libertadores"),
    ("conmebol.sudamericana", "Sul-Americana"),
    ("fifa.intercontinental_cup", "Copa Intercontinental"),
    ("eng.fa", "Copa da Inglaterra"),
    ("eng.league_cup", "Carabao Cup"),
    ("por.taca.portugal", "Taça de Portugal"),
    ("esp.copa_del_rey", "Copa del Rey"),
    ("ita.coppa_italia", "Coppa Italia"),
    ("ger.dfb_pokal", "Copa da Alemanha"),
    ("fra.coupe_de_france", "Copa da França"),
    ("uefa.nations", "Liga das Nações"),
    ("fifa.friendly", "Data FIFA"),
    # bra.copa_do_brasil e por.league_cup/por.taca_da_liga devolveram HTTP
    # 400 nos testes de 27/12 e 29/12/2026; fora até haver slug confirmado.
    # Copa do Brasil e Taça da Liga entram manuais e datadas no index.html.
    # Não inventar slugs.
]

TIMEOUT = 20
TENTATIVAS = 3


def buscar_json(url):
    ultimo_erro = None
    for tentativa in range(TENTATIVAS):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "F-L-LAB-Football-coletor/1.0"})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                return json.load(resp)
        except Exception as exc:  # rede, HTTP, JSON inválido
            ultimo_erro = exc
            if tentativa < TENTATIVAS - 1:
                time.sleep(2 * (tentativa + 1))
    raise ultimo_erro


def inteiro(valor):
    try:
        return int(float(str(valor).replace(",", ".")))
    except (TypeError, ValueError):
        return None


def normalizar_jogos(scoreboard):
    jogos = []
    for evento in scoreboard.get("events", []):
        comps = evento.get("competitions") or [{}]
        competidores = comps[0].get("competitors") or []
        casa = fora = None
        for c in competidores:
            nome = (c.get("team") or {}).get("displayName") or "?"
            item = (nome, inteiro(c.get("score")))
            if c.get("homeAway") == "home":
                casa = item
            elif c.get("homeAway") == "away":
                fora = item
        if not casa or not fora:
            continue
        status = (evento.get("status") or {}).get("type") or {}
        estado = status.get("state") or "pre"  # pre | in | post
        if estado not in ("pre", "in", "post"):
            estado = "pre"
        jogos.append({
            "casa": casa[0],
            "fora": fora[0],
            "golos_casa": casa[1] if estado != "pre" else None,
            "golos_fora": fora[1] if estado != "pre" else None,
            "estado": estado,
            "inicio_iso": evento.get("date"),
            "detalhe": status.get("shortDetail") or status.get("detail") or "",
        })
    jogos.sort(key=lambda j: j["inicio_iso"] or "")
    return jogos


def _stats_por_nome(entry):
    stats = {}
    for s in entry.get("stats") or []:
        nome = s.get("name") or s.get("type")
        valor = s.get("value", s.get("displayValue"))
        if nome:
            stats[nome] = inteiro(valor)
    return stats


def _tabela_de_entries(entries):
    tabela = []
    for i, entry in enumerate(entries or [], start=1):
        stats = _stats_por_nome(entry)
        equipa = (entry.get("team") or {}).get("displayName")
        if not equipa:
            continue
        tabela.append({
            "pos": stats.get("rank") or i,
            "equipa": equipa,
            "j": stats.get("gamesPlayed"),
            "v": stats.get("wins"),
            "e": stats.get("ties"),
            "d": stats.get("losses"),
            "gf": stats.get("pointsFor"),
            "ga": stats.get("pointsAgainst"),
            "sg": stats.get("pointDifferential"),
            "pts": stats.get("points"),
        })
    tabela.sort(key=lambda r: (r["pos"] is None, r["pos"]))
    return tabela or None


def normalizar_tabelas(standings):
    """(tabela única, tabelas por grupo). Formatos por grupos (Libertadores,
    Sul-Americana, Liga das Nações) devolvem a lista de grupos; copas sem
    tabela devolvem (None, None)."""
    grupos = standings.get("children") or []
    if len(grupos) > 1:
        lista = []
        for g in grupos:
            t = _tabela_de_entries((g.get("standings") or {}).get("entries"))
            if t:
                lista.append({"grupo": g.get("name") or "Grupo", "tabela": t})
        return None, lista or None
    entries = None
    if len(grupos) == 1:
        entries = (grupos[0].get("standings") or {}).get("entries")
    elif not grupos and standings.get("standings"):
        entries = standings["standings"].get("entries")
    return _tabela_de_entries(entries), None


def normalizar_lideres(stats_json, chave, top=10):
    for bloco in stats_json.get("stats") or []:
        if bloco.get("name") != chave:
            continue
        lista = []
        for item in bloco.get("leaders") or []:
            if len(lista) >= top:
                break
            atleta = item.get("athlete") or {}
            equipa = (atleta.get("team") or {}).get("displayName")
            nome = atleta.get("displayName")
            valor = inteiro(item.get("value"))
            if not nome or not valor:
                continue  # fora zeros: copas curtas têm cauda de 0 golos
            # displayValue: "Matches: 17, Goals: 16"
            jogos = None
            m = re.search(r"Matches:\s*(\d+)", item.get("displayValue") or "")
            if m:
                jogos = int(m.group(1))
            lista.append({"jogador": nome, "equipa": equipa,
                          "valor": valor, "jogos": jogos})
        return lista or None
    return None


def recolher_competicao(slug, nome, dias):
    jogos = []
    vistos = set()
    for dia in dias:
        url = BASE_SCOREBOARD.format(slug=slug) + "?dates=" + dia.strftime("%Y%m%d")
        for jogo in normalizar_jogos(buscar_json(url)):
            chave = (jogo["inicio_iso"], jogo["casa"], jogo["fora"])
            if chave not in vistos:
                vistos.add(chave)
                jogos.append(jogo)
    jogos.sort(key=lambda j: j["inicio_iso"] or "")
    tabela = tabela_grupos = None
    try:
        tabela, tabela_grupos = normalizar_tabelas(
            buscar_json(BASE_STANDINGS.format(slug=slug)))
    except Exception:
        pass  # tabela é bónus; jogos já vieram
    artilharia = assistencias = None
    if slug not in SEM_STATS:
        try:
            stats = buscar_json(BASE_STATS.format(slug=slug))
            artilharia = normalizar_lideres(stats, "goalsLeaders")
            assistencias = normalizar_lideres(stats, "assistsLeaders")
        except Exception:
            pass  # líderes são bónus; falha parcial não deita o resto
    return {"slug": slug, "nome": nome, "jogos": jogos, "tabela": tabela,
            "tabela_grupos": tabela_grupos,
            "artilharia": artilharia, "assistencias": assistencias}


# --- NBA e Fórmula 1 (endpoints ESPN próprios, testados a 29/12/2026) ---
BASE_NBA_SB = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
BASE_NBA_ST = "https://site.api.espn.com/apis/v2/sports/basketball/nba/standings"
BASE_F1_ST = "https://site.api.espn.com/apis/v2/sports/racing/f1/standings"


def recolher_nba(dias):
    """Classificação por conferência (ordenada pelo playoffSeed) + jogos
    ontem/hoje/amanhã. Líderes individuais não vêm do statistics da ESPN
    (devolve vazio); entram manuais e datados no index.html."""
    confs = []
    for conf in buscar_json(BASE_NBA_ST).get("children") or []:
        equipas = []
        for entry in (conf.get("standings") or {}).get("entries") or []:
            stats = _stats_por_nome(entry)
            nome = (entry.get("team") or {}).get("displayName")
            if not nome:
                continue
            equipas.append({"pos": stats.get("playoffSeed"), "equipa": nome,
                            "v": stats.get("wins"), "d": stats.get("losses")})
        equipas.sort(key=lambda r: (r["pos"] is None, r["pos"]))
        if equipas:
            confs.append({"conferencia": conf.get("name"), "equipas": equipas})
    jogos, vistos = [], set()
    for dia in dias:
        url = BASE_NBA_SB + "?dates=" + dia.strftime("%Y%m%d")
        for jogo in normalizar_jogos(buscar_json(url)):
            chave = (jogo["inicio_iso"], jogo["casa"], jogo["fora"])
            if chave not in vistos:
                vistos.add(chave)
                jogos.append(jogo)
    jogos.sort(key=lambda j: j["inicio_iso"] or "")
    return {"conferencias": confs, "jogos": jogos}


def recolher_f1():
    """Classificação final de pilotos e construtores (rank + pontos)."""
    saida = {"pilotos": [], "construtores": []}
    for bloco in buscar_json(BASE_F1_ST).get("children") or []:
        chave = ("pilotos" if "Driver" in (bloco.get("name") or "")
                 else "construtores")
        for entry in (bloco.get("standings") or {}).get("entries") or []:
            stats = {}
            for st in entry.get("stats") or []:
                if st.get("name"):
                    stats[st["name"]] = inteiro(st.get("value"))
            nome = ((entry.get("athlete") or {}).get("displayName")
                    or (entry.get("team") or {}).get("displayName"))
            pts = stats.get("championshipPts", stats.get("points"))
            if nome and pts is not None:
                saida[chave].append({"pos": stats.get("rank"), "nome": nome,
                                     "pts": pts})
        saida[chave].sort(key=lambda r: (r["pos"] is None, r["pos"]))
    return saida


def main():
    agora = datetime.now(LISBOA)
    dias = [agora - timedelta(days=1), agora, agora + timedelta(days=1)]
    competicoes = []
    erros = []
    for slug, nome in COMPETICOES:
        try:
            competicoes.append(recolher_competicao(slug, nome, dias))
        except Exception as exc:
            erros.append({"slug": slug, "erro": str(exc)[:200]})
    if not competicoes:
        print("ERRO: todas as competições falharam; dados.json não foi tocado.",
              file=sys.stderr)
        return 1
    dados = {
        "atualizado_em": agora.isoformat(timespec="seconds"),
        "fonte": "ESPN (endpoints públicos)",
        "competicoes": competicoes,
        "erros": erros,
    }
    # NBA/F1 são bónus: falha aqui não deita o futebol abaixo.
    for chave, fn in (("nba", lambda: recolher_nba(dias)),
                      ("f1", recolher_f1)):
        try:
            dados[chave] = fn()
        except Exception as exc:
            erros.append({"slug": chave, "erro": str(exc)[:200]})
    destino = os.environ.get(
        "DADOS_JSON",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dados.json"))
    destino = os.path.normpath(destino)
    temporario = destino + ".tmp"
    with open(temporario, "w", encoding="utf-8") as fh:
        json.dump(dados, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(temporario, destino)
    total_jogos = sum(len(c["jogos"]) for c in competicoes)
    print(f"OK: {len(competicoes)} competições, {total_jogos} jogos, "
          f"{len(erros)} erros -> {destino}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
