"""Etapa 1 — cria as coleções com validação ($jsonSchema).

MODELO DE DOCUMENTOS
  partidas { _id (ID da partida no dataset), temporada, rodada, data (dia e hora), arena,
             mandante  { clube, gols, tecnico, formacao,
                         estatisticas { chutes, chutes_no_alvo, posse_de_bola, passes,
                                        precisao_passes, faltas, cartoes_amarelos,
                                        cartoes_vermelhos, impedimentos, escanteios } },
             visitante { mesmo formato do mandante },
             resultado ("mandante" | "visitante" | "empate"), vencedor (clube ou null),
             gols[ {clube, atleta, minuto, acrescimo, tipo} ],               (2014 em diante)
             cartoes[ {clube, cor, atleta, camisa, posicao, minuto, acrescimo} ],  (2014 em diante)
             problemas_qualidade[ ] }
  clubes        { _id (nome do clube), estado, regiao }
  classificacao { temporada, clube, posicao, pontos, jogos, vitorias, empates, derrotas,
                  gols_pro, gols_contra, saldo, aproveitamento }   (gerada pela Q2 com $merge)

Por que estatísticas, gols e cartões ficam EMBUTIDOS na partida?
  - Só existem dentro de um jogo e são sempre lidos junto com ele.
  - Os 4 arquivos do dataset repetem o ID da partida em cada linha; embutir junta tudo
    num documento só, sem precisar de junção na hora da consulta.
  - Uma partida tem poucos gols e cartões (o recorde é 11 gols), então o documento não
    cresce sem limite.
Por que `clubes` é uma coleção separada?
  - Estado e região são dados do clube, não do jogo: 45 clubes compartilhados por 8.785
    partidas. A partida guarda só o nome e busca o resto por $lookup quando precisa.
Por que `classificacao` é uma coleção?
  - A tabela de cada temporada é um resultado calculado (Q2). Gravada com $merge, ela vira
    uma coleção que outras perguntas consultam sem refazer a conta (Q9).

Rode de dentro da pasta scripts:  py 01_criar_colecoes.py
"""
from datetime import datetime

from pymongo.errors import WriteError

from config import REGIAO_DO_ESTADO, REGIOES, TEMPORADAS, get_db

db = get_db()
for nome in ["partidas", "clubes", "classificacao"]:
    db.drop_collection(nome)

inteiro_nao_negativo = {"bsonType": "int", "minimum": 0}
percentual = {"bsonType": ["int", "null"], "minimum": 0, "maximum": 100}
minuto = {"bsonType": "int", "minimum": 0, "maximum": 90}
acrescimo = {"bsonType": "int", "minimum": 0, "maximum": 30}

estatisticas = {
    "bsonType": ["object", "null"],
    "properties": {
        "chutes": inteiro_nao_negativo, "chutes_no_alvo": inteiro_nao_negativo,
        "posse_de_bola": percentual, "passes": inteiro_nao_negativo, "precisao_passes": percentual,
        "faltas": inteiro_nao_negativo, "cartoes_amarelos": inteiro_nao_negativo,
        "cartoes_vermelhos": inteiro_nao_negativo, "impedimentos": inteiro_nao_negativo,
        "escanteios": inteiro_nao_negativo}}

time = {
    "bsonType": "object",
    "required": ["clube", "gols"],
    "properties": {
        "clube": {"bsonType": "string"},
        "gols": inteiro_nao_negativo,
        "tecnico": {"bsonType": ["string", "null"]},
        "formacao": {"bsonType": ["string", "null"]},
        "estatisticas": estatisticas}}

db.create_collection("partidas", validator={"$jsonSchema": {
    "bsonType": "object",
    "required": ["temporada", "rodada", "data", "mandante", "visitante", "resultado", "gols", "cartoes",
                 "problemas_qualidade"],
    "properties": {
        "temporada": {"bsonType": "int", "minimum": min(TEMPORADAS), "maximum": max(TEMPORADAS)},
        "rodada": {"bsonType": "int", "minimum": 1, "maximum": 46},
        "data": {"bsonType": "date"},
        "arena": {"bsonType": ["string", "null"]},
        "mandante": time,
        "visitante": time,
        "resultado": {"enum": ["mandante", "visitante", "empate"]},
        "vencedor": {"bsonType": ["string", "null"]},
        "gols": {"bsonType": "array", "items": {
            "bsonType": "object",
            "required": ["clube", "atleta", "minuto", "acrescimo", "tipo"],
            "properties": {"clube": {"bsonType": "string"}, "atleta": {"bsonType": "string"},
                           "minuto": minuto, "acrescimo": acrescimo,
                           "tipo": {"enum": ["Normal", "Pênalti", "Contra"]}}}},
        "cartoes": {"bsonType": "array", "items": {
            "bsonType": "object",
            "required": ["clube", "cor", "minuto", "acrescimo"],
            "properties": {"clube": {"bsonType": "string"}, "cor": {"enum": ["Amarelo", "Vermelho"]},
                           "atleta": {"bsonType": ["string", "null"]}, "camisa": {"bsonType": ["int", "null"]},
                           "posicao": {"bsonType": ["string", "null"]}, "minuto": minuto, "acrescimo": acrescimo}}},
        "problemas_qualidade": {"bsonType": "array", "items": {"bsonType": "string"}},
    }}}, validationAction="error")

db.create_collection("clubes", validator={"$jsonSchema": {
    "bsonType": "object",
    "required": ["estado", "regiao"],
    "properties": {"estado": {"enum": sorted(REGIAO_DO_ESTADO)}, "regiao": {"enum": list(REGIOES)}}}})

# classificacao é escrita pela Q2 com $merge, que exige um índice único nos campos de junção
db.create_collection("classificacao")
db.classificacao.create_index([("temporada", 1), ("clube", 1)], unique=True)

print("Coleções criadas:", sorted(db.list_collection_names()))

# Prova de que a validação funciona: placar negativo e resultado inexistente são rejeitados
try:
    db.partidas.insert_one({"temporada": 2024, "rodada": 1, "data": datetime(2024, 4, 13),
                            "mandante": {"clube": "Sport", "gols": -1}, "visitante": {"clube": "Nautico", "gols": 0},
                            "resultado": "goleada", "gols": [], "cartoes": [], "problemas_qualidade": []})
    print("ERRO: o documento inválido foi aceito")
except WriteError:
    print("Validação ativa: partida com placar -1 e resultado 'goleada' foi rejeitada, como esperado")