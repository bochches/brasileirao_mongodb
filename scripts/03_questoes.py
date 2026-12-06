"""Perguntas de negócio respondidas com aggregation pipelines.

Tema: o que decide um jogo e quem domina o Campeonato Brasileiro de 2003 a 2024.
Base: 8.785 partidas da Série A, com gols, cartões e técnicos de 2014 a 2024 e
estatísticas de jogo de 2015 a 2023.

Q1. Jogar em casa ainda é vantagem? (2003-2024, com o ano sem público de 2020)
Q2. Classificação de cada temporada e os campeões (grava a coleção `classificacao` com $merge)
Q3. Maiores artilheiros (2014-2024)
Q4. Em que minutos saem os gols? (2014-2024)
Q5. Maiores goleadas (2003-2024)
Q6. Quais clubes levam mais cartões por jogo? (2014-2024, mínimo 100 jogos)
Q7. Técnicos com melhor aproveitamento (2014-2024, mínimo 100 jogos)
Q8. Ter mais posse de bola ganha jogo? (jogos com estatística, 2014-2023)
Q9. Como os clubes do Nordeste se saem na Série A? ($lookup em `clubes`)
Q10. Quem abre o placar vence? E quem mais vira jogo? (2014-2024)

APROVEITAMENTO = pontos conquistados / pontos disputados (3 por jogo).

Rode de dentro da pasta scripts, depois do ETL:  py 03_questoes.py
Cada resposta também é salva em resultados/qN_*.json.
"""
import json
import os

from config import RESULTS_DIR, get_db

db = get_db()


def titulo(texto):
    print("\n" + "=" * 78)
    print(texto)
    print("=" * 78)


def salvar(nome, dados):
    with open(os.path.join(RESULTS_DIR, f"{nome}.json"), "w", encoding="utf-8") as f:
        json.dump(dados, f, indent=2, ensure_ascii=False, default=str)


def num(v, casas=0):
    """Formato brasileiro: 12345.6 -> 12.345,6"""
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pct(condicao):
    """Média de (100 se verdadeiro, 0 se falso) = percentual de documentos que atendem."""
    return {"$avg": {"$cond": [condicao, 100, 0]}}


def aproveitamento(pontos="$pontos", jogos="$jogos"):
    return {"$multiply": [{"$divide": [pontos, {"$multiply": [3, jogos]}]}, 100]}


# Estágios reaproveitados em Q2 e Q7: cada partida vira duas linhas, uma por clube,
# já com gols pró, gols contra e pontos daquele clube no jogo.
POR_CLUBE = [
    {"$project": {"temporada": 1, "linhas": [
        {"clube": "$mandante.clube", "tecnico": "$mandante.tecnico", "gp": "$mandante.gols", "gc": "$visitante.gols"},
        {"clube": "$visitante.clube", "tecnico": "$visitante.tecnico", "gp": "$visitante.gols", "gc": "$mandante.gols"},
    ]}},
    {"$unwind": "$linhas"},
    {"$replaceWith": {"$mergeObjects": [{"temporada": "$temporada"}, "$linhas"]}},
    {"$addFields": {
        "v": {"$cond": [{"$gt": ["$gp", "$gc"]}, 1, 0]},
        "e": {"$cond": [{"$eq": ["$gp", "$gc"]}, 1, 0]},
        "d": {"$cond": [{"$lt": ["$gp", "$gc"]}, 1, 0]}}},
    {"$addFields": {"pontos": {"$add": [{"$multiply": [3, "$v"]}, "$e"]}}},
]

# ===========================================================================
# Q1 — Jogar em casa ainda é vantagem?
# ===========================================================================
titulo("Q1. Jogar em casa ainda é vantagem? (2003-2024)")
q1 = list(db.partidas.aggregate([
    {"$group": {"_id": "$temporada", "jogos": {"$sum": 1},
                "gols": {"$sum": {"$add": ["$mandante.gols", "$visitante.gols"]}},
                "pct_mandante": pct({"$eq": ["$resultado", "mandante"]}),
                "pct_empate": pct({"$eq": ["$resultado", "empate"]}),
                "pct_visitante": pct({"$eq": ["$resultado", "visitante"]})}},
    {"$addFields": {"gols_por_jogo": {"$divide": ["$gols", "$jogos"]}}},
    {"$sort": {"_id": 1}},
]))
print(f"{'Temp.':6s} {'Jogos':>6s} {'Gols/jogo':>10s} {'Mandante':>9s} {'Empate':>7s} {'Visitante':>10s}")
for d in q1:
    nota = "  <- sem público (pandemia)" if d["_id"] == 2020 else ""
    print(f"{d['_id']:<6d} {d['jogos']:>6d} {num(d['gols_por_jogo'], 2):>10s} {num(d['pct_mandante'], 1):>8s}% "
          f"{num(d['pct_empate'], 1):>6s}% {num(d['pct_visitante'], 1):>9s}%{nota}")
antes = [d for d in q1 if d["_id"] <= 2019]
media_antes = sum(d["pct_mandante"] * d["jogos"] for d in antes) / sum(d["jogos"] for d in antes)
depois = [d for d in q1 if d["_id"] >= 2020]
media_depois = sum(d["pct_mandante"] * d["jogos"] for d in depois) / sum(d["jogos"] for d in depois)
print(f"\nMandante venceu {num(media_antes, 1)}% dos jogos de 2003 a 2019; "
      f"em 2020, sem torcida, {num(next(d for d in q1 if d['_id'] == 2020)['pct_mandante'], 1)}%; "
      f"de 2020 a 2024, {num(media_depois, 1)}%.")
salvar("q1_mando_de_campo", q1)

# ===========================================================================
# Q2 — Classificação de cada temporada (grava a coleção classificacao)
# ===========================================================================
titulo("Q2. Classificação de cada temporada")
db.partidas.aggregate(POR_CLUBE + [
    {"$group": {"_id": {"temporada": "$temporada", "clube": "$clube"}, "jogos": {"$sum": 1},
                "pontos": {"$sum": "$pontos"}, "vitorias": {"$sum": "$v"}, "empates": {"$sum": "$e"},
                "derrotas": {"$sum": "$d"}, "gols_pro": {"$sum": "$gp"}, "gols_contra": {"$sum": "$gc"}}},
    {"$project": {"_id": 0, "temporada": "$_id.temporada", "clube": "$_id.clube", "jogos": 1, "pontos": 1,
                  "vitorias": 1, "empates": 1, "derrotas": 1, "gols_pro": 1, "gols_contra": 1,
                  "saldo": {"$subtract": ["$gols_pro", "$gols_contra"]}, "aproveitamento": aproveitamento()}},
    # critérios de desempate da CBF: pontos, vitórias, saldo de gols, gols marcados.
    # $rank só aceita um campo de ordenação, então os quatro viram um número só:
    # pontos * 10^8 + vitórias * 10^6 + (saldo + 500) * 10^3 + gols pró
    {"$addFields": {"criterio": {"$add": [{"$multiply": ["$pontos", 100_000_000]},
                                          {"$multiply": ["$vitorias", 1_000_000]},
                                          {"$multiply": [{"$add": ["$saldo", 500]}, 1_000]}, "$gols_pro"]}}},
    {"$setWindowFields": {"partitionBy": "$temporada", "sortBy": {"criterio": -1},
                          "output": {"posicao": {"$rank": {}},
                                     "clubes_na_temporada": {"$count": {}, "window": {"documents": ["unbounded", "unbounded"]}}}}},
    # em 2003 caíram 2 clubes; nas outras temporadas, 4
    {"$addFields": {"rebaixado": {"$gt": ["$posicao", {"$subtract": [
        "$clubes_na_temporada", {"$cond": [{"$eq": ["$temporada", 2003]}, 2, 4]}]}]}}},
    {"$unset": "criterio"},
    {"$merge": {"into": "classificacao", "on": ["temporada", "clube"], "whenMatched": "replace",
                "whenNotMatched": "insert"}},
])
print(f"Coleção classificacao: {db.classificacao.count_documents({})} documentos\n")
campeoes = list(db.classificacao.find({"posicao": 1}, {"_id": 0}).sort("temporada", 1))
print("Campeões:")
for d in campeoes:
    print(f"  {d['temporada']}  {d['clube']:15s} {d['pontos']:>3d} pts  ({d['vitorias']}V {d['empates']}E "
          f"{d['derrotas']}D)  aproveitamento {num(d['aproveitamento'], 1)}%")
titulos = list(db.classificacao.aggregate([
    {"$match": {"posicao": 1}},
    {"$group": {"_id": "$clube", "titulos": {"$sum": 1}, "anos": {"$push": "$temporada"}}},
    {"$sort": {"titulos": -1, "_id": 1}},
]))
print("\nTítulos por clube:", "  ".join(f"{d['_id']} {d['titulos']}" for d in titulos))
salvar("q2_classificacao", {"campeoes": campeoes, "titulos": titulos,
                            "tabelas": list(db.classificacao.find({}, {"_id": 0}).sort([("temporada", 1), ("posicao", 1)]))})

# ===========================================================================
# Q3 — Maiores artilheiros (2014-2024)
# ===========================================================================
titulo("Q3. Maiores artilheiros (2014-2024)")
q3 = list(db.partidas.aggregate([
    {"$match": {"temporada": {"$gte": 2014}}},
    {"$unwind": "$gols"},
    {"$match": {"gols.tipo": {"$ne": "Contra"}}},  # gol contra não conta para quem marcou
    {"$group": {"_id": {"atleta": "$gols.atleta", "clube": "$gols.clube"}, "gols": {"$sum": 1},
                "penaltis": {"$sum": {"$cond": [{"$eq": ["$gols.tipo", "Pênalti"]}, 1, 0]}}}},
    {"$group": {"_id": "$_id.atleta", "gols": {"$sum": "$gols"}, "penaltis": {"$sum": "$penaltis"},
                "clubes": {"$push": {"clube": "$_id.clube", "gols": "$gols"}}}},
    {"$addFields": {"clubes": {"$sortArray": {"input": "$clubes", "sortBy": {"gols": -1}}}}},
    {"$sort": {"gols": -1, "_id": 1}},
    {"$limit": 10},
]))
for d in q3:
    clubes = ", ".join(f"{c['clube']} ({c['gols']})" for c in d["clubes"])
    print(f"  {d['_id']:30s} {d['gols']:>4d} gols ({d['penaltis']} de pênalti)  {clubes}")
salvar("q3_artilheiros", q3)

# ===========================================================================
# Q4 — Em que minutos saem os gols? (2014-2024)
# ===========================================================================
titulo("Q4. Gols por faixa de minuto (2014-2024)")
FAIXAS = {0: "0-15", 16: "16-30", 31: "31-45 (+acréscimos)", 46: "46-60", 61: "61-75", 76: "76-90 (+acréscimos)"}
q4 = list(db.partidas.aggregate([
    {"$match": {"temporada": {"$gte": 2014}}},
    {"$unwind": "$gols"},
    {"$bucket": {"groupBy": "$gols.minuto", "boundaries": [0, 16, 31, 46, 61, 76, 91],
                 "output": {"gols": {"$sum": 1},
                            "nos_acrescimos": {"$sum": {"$cond": [{"$gt": ["$gols.acrescimo", 0]}, 1, 0]}}}}},
]))
total = sum(d["gols"] for d in q4)
for d in q4:
    d["faixa"] = FAIXAS[d["_id"]]
    d["pct"] = d["gols"] / total * 100
    print(f"  {d['faixa']:22s} {num(d['gols']):>6s} gols ({num(d['pct'], 1):>4s}%)   {num(d['nos_acrescimos']):>4s} nos acréscimos")
print(f"\nTotal: {num(total)} gols; {num(sum(d['nos_acrescimos'] for d in q4))} saíram nos acréscimos.")
salvar("q4_gols_por_minuto", q4)

# ===========================================================================
# Q5 — Maiores goleadas (2003-2024)
# ===========================================================================
titulo("Q5. Maiores goleadas (2003-2024)")
q5 = list(db.partidas.aggregate([
    {"$addFields": {"diferenca": {"$abs": {"$subtract": ["$mandante.gols", "$visitante.gols"]}},
                    "total_gols": {"$add": ["$mandante.gols", "$visitante.gols"]}}},
    {"$sort": {"diferenca": -1, "total_gols": -1, "data": 1}},
    {"$limit": 10},
    {"$project": {"temporada": 1, "rodada": 1, "data": 1, "arena": 1, "diferenca": 1,
                  "mandante": "$mandante.clube", "gols_mandante": "$mandante.gols",
                  "visitante": "$visitante.clube", "gols_visitante": "$visitante.gols"}},
]))
for d in q5:
    print(f"  {d['data']:%d/%m/%Y}  {d['mandante']:>14s} {d['gols_mandante']} x {d['gols_visitante']} "
          f"{d['visitante']:14s} (rodada {d['rodada']})")
salvar("q5_goleadas", q5)

# ===========================================================================
# Q6 — Cartões por jogo, por clube (2014-2024, mínimo 100 jogos)
# ===========================================================================
titulo("Q6. Cartões por jogo, por clube (2014-2024, mínimo 100 jogos)")
cartoes_do = lambda lado: {"$filter": {"input": "$cartoes", "cond": {"$eq": ["$$this.clube", f"${lado}.clube"]}}}
q6 = list(db.partidas.aggregate([
    {"$match": {"temporada": {"$gte": 2014}}},
    {"$project": {"linhas": [{"clube": "$mandante.clube", "cartoes": cartoes_do("mandante")},
                             {"clube": "$visitante.clube", "cartoes": cartoes_do("visitante")}]}},
    {"$unwind": "$linhas"},
    {"$group": {"_id": "$linhas.clube", "jogos": {"$sum": 1},
                "cartoes": {"$sum": {"$size": "$linhas.cartoes"}},
                "vermelhos": {"$sum": {"$size": {"$filter": {"input": "$linhas.cartoes",
                                                             "cond": {"$eq": ["$$this.cor", "Vermelho"]}}}}}}},
    {"$match": {"jogos": {"$gte": 100}}},
    {"$addFields": {"por_jogo": {"$divide": ["$cartoes", "$jogos"]}}},
    {"$sort": {"por_jogo": -1}},
]))
print(f"  {'Clube':15s} {'Jogos':>6s} {'Cartões':>8s} {'Vermelhos':>10s} {'Por jogo':>9s}")
for d in q6[:10]:
    print(f"  {d['_id']:15s} {d['jogos']:>6d} {d['cartoes']:>8d} {d['vermelhos']:>10d} {num(d['por_jogo'], 2):>9s}")
u = q6[-1]
print(f"\nMenos cartões: {u['_id']}, {num(u['por_jogo'], 2)} por jogo ({len(q6)} clubes com 100 jogos ou mais)")
salvar("q6_cartoes_por_clube", q6)

# ===========================================================================
# Q7 — Técnicos com melhor aproveitamento (2014-2024, mínimo 100 jogos)
# ===========================================================================
titulo("Q7. Técnicos com melhor aproveitamento (2014-2024, mínimo 100 jogos)")
q7 = list(db.partidas.aggregate([{"$match": {"temporada": {"$gte": 2014}}}] + POR_CLUBE + [
    {"$match": {"tecnico": {"$ne": None}}},
    {"$group": {"_id": "$tecnico", "jogos": {"$sum": 1}, "pontos": {"$sum": "$pontos"},
                "vitorias": {"$sum": "$v"}, "empates": {"$sum": "$e"}, "derrotas": {"$sum": "$d"},
                "clubes": {"$addToSet": "$clube"}}},
    {"$match": {"jogos": {"$gte": 100}}},
    {"$addFields": {"aproveitamento": aproveitamento()}},
    {"$sort": {"aproveitamento": -1}},
    {"$limit": 10},
]))
for d in q7:
    print(f"  {d['_id']:24s} {d['jogos']:>4d} jogos  {num(d['aproveitamento'], 1):>5s}%  "
          f"({d['vitorias']}V {d['empates']}E {d['derrotas']}D)  {', '.join(sorted(d['clubes']))}")
salvar("q7_tecnicos", q7)

# ===========================================================================
# Q8 — Ter mais posse de bola ganha jogo? (jogos com estatística dos dois clubes)
# ===========================================================================
titulo("Q8. Ter mais posse de bola ganha jogo? (jogos com estatística, 2014-2023)")


def desfecho_de_quem_teve_mais(campo):
    """Para o lado com mais `campo`: venceu, empatou ou perdeu? (igual = 'igual')"""
    m, v = f"$mandante.estatisticas.{campo}", f"$visitante.estatisticas.{campo}"
    return {"$switch": {"branches": [
        {"case": {"$eq": [m, v]}, "then": "igual"},
        {"case": {"$eq": ["$resultado", "empate"]}, "then": "empatou"},
        {"case": {"$eq": [{"$gt": [m, v]}, {"$eq": ["$resultado", "mandante"]}]}, "then": "venceu"},
    ], "default": "perdeu"}}


def contar(campo):
    return [{"$group": {"_id": desfecho_de_quem_teve_mais(campo), "jogos": {"$sum": 1}}}, {"$sort": {"_id": 1}}]


q8 = db.partidas.aggregate([
    {"$match": {"mandante.estatisticas.posse_de_bola": {"$ne": None},
                "visitante.estatisticas.posse_de_bola": {"$ne": None}}},
    {"$facet": {"posse": contar("posse_de_bola"), "chutes_no_alvo": contar("chutes_no_alvo"),
                "temporadas": [{"$group": {"_id": None, "de": {"$min": "$temporada"}, "ate": {"$max": "$temporada"},
                                           "jogos": {"$sum": 1}}}]}},
]).next()
t = q8["temporadas"][0]
print(f"{num(t['jogos'])} partidas com estatística dos dois clubes ({t['de']} a {t['ate']})\n")
for chave, rotulo in [("posse", "mais posse de bola"), ("chutes_no_alvo", "mais chutes no alvo")]:
    c = {d["_id"]: d["jogos"] for d in q8[chave]}
    base = c.get("venceu", 0) + c.get("empatou", 0) + c.get("perdeu", 0)
    print(f"Quem teve {rotulo:20s} venceu {num(c.get('venceu', 0) / base * 100, 1):>4s}%  "
          f"empatou {num(c.get('empatou', 0) / base * 100, 1):>4s}%  perdeu {num(c.get('perdeu', 0) / base * 100, 1):>4s}%"
          f"   ({num(base)} jogos; {num(c.get('igual', 0))} empatados nesse número ficam de fora)")
salvar("q8_posse_e_chutes", q8)

# ===========================================================================
# Q9 — Como os clubes do Nordeste se saem na Série A? ($lookup em clubes)
# ===========================================================================
titulo("Q9. Clubes do Nordeste na Série A (2003-2024)")
q9 = list(db.classificacao.aggregate([
    {"$lookup": {"from": "clubes", "localField": "clube", "foreignField": "_id", "as": "info"}},
    {"$unwind": "$info"},
    {"$match": {"info.regiao": "Nordeste"}},
    {"$group": {"_id": "$clube", "estado": {"$first": "$info.estado"}, "temporadas": {"$sum": 1},
                "melhor_posicao": {"$min": "$posicao"}, "rebaixamentos": {"$sum": {"$cond": ["$rebaixado", 1, 0]}},
                "pontos": {"$sum": "$pontos"}, "jogos": {"$sum": "$jogos"},
                "anos": {"$push": "$temporada"}}},
    {"$addFields": {"aproveitamento": aproveitamento(), "anos": {"$sortArray": {"input": "$anos", "sortBy": 1}}}},
    {"$sort": {"temporadas": -1, "aproveitamento": -1}},
]))
print(f"  {'Clube':12s} {'UF':3s} {'Temporadas':>10s} {'Melhor':>7s} {'Quedas':>7s} {'Aproveit.':>10s}")
for d in q9:
    print(f"  {d['_id']:12s} {d['estado']:3s} {d['temporadas']:>10d} {str(d['melhor_posicao']) + 'º':>7s} "
          f"{d['rebaixamentos']:>7d} {num(d['aproveitamento'], 1):>9s}%")
por_regiao = list(db.classificacao.aggregate([
    {"$lookup": {"from": "clubes", "localField": "clube", "foreignField": "_id", "as": "info"}},
    {"$unwind": "$info"},
    {"$group": {"_id": "$info.regiao", "participacoes": {"$sum": 1}, "titulos": {"$sum": {"$cond": [{"$eq": ["$posicao", 1]}, 1, 0]}},
                "pontos": {"$sum": "$pontos"}, "jogos": {"$sum": "$jogos"}}},
    {"$addFields": {"aproveitamento": aproveitamento()}},
    {"$sort": {"participacoes": -1}},
]))
print("\nPor região: " + "  ".join(f"{d['_id']} {d['participacoes']} participações, {d['titulos']} títulos, "
                                   f"{num(d['aproveitamento'], 1)}%" for d in por_regiao))
salvar("q9_nordeste", {"clubes": q9, "por_regiao": por_regiao})

# ===========================================================================
# Q10 — Quem abre o placar vence? E quem mais vira jogo? (2014-2024)
# ===========================================================================
titulo("Q10. Quem abre o placar vence? E quem mais vira jogo? (2014-2024)")
q10 = db.partidas.aggregate([
    {"$match": {"temporada": {"$gte": 2014}, "gols.0": {"$exists": True}}},
    # primeiro gol do jogo: ordena a lista embutida pelo minuto (45+2 vem antes de 46)
    {"$addFields": {"primeiro": {"$first": {"$sortArray": {"input": "$gols", "sortBy": {"minuto": 1, "acrescimo": 1}}}}}},
    {"$addFields": {"desfecho": {"$switch": {"branches": [
        {"case": {"$eq": ["$resultado", "empate"]}, "then": "empatou"},
        {"case": {"$eq": ["$vencedor", "$primeiro.clube"]}, "then": "venceu"}], "default": "perdeu"}}}},
    {"$facet": {
        "geral": [{"$group": {"_id": "$desfecho", "jogos": {"$sum": 1}}}, {"$sort": {"jogos": -1}}],
        "viradas": [{"$match": {"desfecho": "perdeu"}},
                    {"$group": {"_id": "$vencedor", "viradas": {"$sum": 1}}},
                    {"$sort": {"viradas": -1, "_id": 1}}, {"$limit": 10}],
        "viradas_sofridas": [{"$match": {"desfecho": "perdeu"}},
                             {"$group": {"_id": "$primeiro.clube", "viradas_sofridas": {"$sum": 1}}},
                             {"$sort": {"viradas_sofridas": -1, "_id": 1}}, {"$limit": 5}],
    }},
]).next()
total = sum(d["jogos"] for d in q10["geral"])
print("Quem abre o placar: " + "  ".join(f"{d['_id']} {num(d['jogos'] / total * 100, 1)}%" for d in q10["geral"])
      + f"   ({num(total)} jogos com gol)")
print("Mais viradas a favor: " + "  ".join(f"{d['_id']} {d['viradas']}" for d in q10["viradas"]))
print("Mais viradas sofridas: " + "  ".join(f"{d['_id']} {d['viradas_sofridas']}" for d in q10["viradas_sofridas"]))
salvar("q10_viradas", q10)