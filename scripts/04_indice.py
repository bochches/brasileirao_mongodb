"""Etapa 4 — experimento de índice: a mesma consulta com três planos de execução.

Consulta típica de um site de estatísticas: "jogos em que Gabriel Barbosa marcou,
do mais recente ao mais antigo". O nome do jogador está DENTRO da lista `gols` de cada
partida, então o índice é multikey: o MongoDB cria uma entrada para cada atleta da lista.

  1. Sem índice ($natural) .......................... lê a coleção inteira (COLLSCAN)
                                                       e ordena em memória (SORT)
  2. Índice multikey {gols.atleta} .................. acha só os jogos dele, mas ainda
                                                       ordena em memória
  3. Índice {gols.atleta, data: -1} ................. igualdade no atleta e depois a data:
                                                       já entrega na ordem, sem SORT

O explain("executionStats") mostra docsExamined (documentos lidos), keysExamined
(entradas de índice lidas), se houve SORT em memória e se o índice é multikey.

Rode de dentro da pasta scripts, depois do ETL:  py 04_indices.py
"""
from config import get_db

db = get_db()

filtro = {"gols.atleta": "Gabriel Barbosa"}
ATLETA = "gols_atleta"
ATLETA_DATA = "gols_atleta_data"


def estagios(plano):
    """Lista os estágios do plano vencedor, do mais externo ao mais interno."""
    lista, e = [], plano["queryPlanner"]["winningPlan"]
    e = e.get("queryPlan", e)  # o MongoDB 7+ às vezes embrulha o plano em queryPlan
    multikey = False
    while e:
        lista.append(e["stage"])
        multikey = multikey or e.get("isMultiKey", False)
        e = e.get("inputStage")
    return " > ".join(lista), multikey


def medir(rotulo, hint):
    plano = db.partidas.find(filtro).sort("data", -1).hint(hint).explain()
    s = plano["executionStats"]
    etapas, multikey = estagios(plano)
    print(f"{rotulo:34s} {etapas:24s} docs={s['totalDocsExamined']:>6,} chaves={s['totalKeysExamined']:>5,} "
          f"devolvidos={s['nReturned']:>4,} multikey={'sim' if multikey else 'não':3s} tempo={s['executionTimeMillis']:>3} ms")


for nome in (ATLETA, ATLETA_DATA):
    if nome in db.partidas.index_information():
        db.partidas.drop_index(nome)
db.partidas.create_index([("gols.atleta", 1)], name=ATLETA)
db.partidas.create_index([("gols.atleta", 1), ("data", -1)], name=ATLETA_DATA)

print(f"Partidas na coleção: {db.partidas.count_documents({}):,}\n".replace(",", "."))
medir("1. Sem índice", [("$natural", 1)])
medir("2. Índice {gols.atleta}", ATLETA)
medir("3. Índice {gols.atleta, data: -1}", ATLETA_DATA)

# Sem hint, o MongoDB escolhe sozinho: deve ficar com o índice 3
plano = db.partidas.find(filtro).sort("data", -1).explain()
vencedor = plano["queryPlanner"]["winningPlan"]
vencedor = vencedor.get("queryPlan", vencedor)
while vencedor and "indexName" not in vencedor:
    vencedor = vencedor.get("inputStage")
print(f"\nSem hint(), o otimizador escolheu: {vencedor['indexName'] if vencedor else 'nenhum índice'}")