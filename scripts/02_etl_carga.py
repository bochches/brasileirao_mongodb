"""Etapa 2 — ETL: lê os 4 arquivos do dataset, limpa, junta e carrega no MongoDB.

O arquivo de partidas vira a base do documento. As estatísticas (uma linha por clube
em cada jogo), os gols e os cartões são agrupados pelo ID da partida e embutidos nela.

Problemas de qualidade encontrados e tratados (contados no relatório de carga):
  T1 temporada que atravessa o ano (2020 terminou em fev/2021) .. a temporada sai da
                                                     sequência de rodadas, não do ano da data
  R1 coluna "vencedor" diferente do placar .......... o placar prevalece
  E1 estatísticas todas zeradas (antes de 2015) ..... estatisticas = null (é "sem dados")
  E2 posse e precisão como texto ("56%") ............ número inteiro (56)
  E3 a palavra "None" no lugar de um número ......... null
  M1 minuto com acréscimo ("90+3") .................. minuto = 90 e acrescimo = 3
  A1 mesmo jogador com dois nomes ................... nome unificado (ALIAS_ATLETAS)
  A2 nome de arena com espaço sobrando .............. espaço removido
  C1 posição "Zagueira" ............................. "Zagueiro"
  C2 cartão sem nome do atleta ou sem camisa ........ null
  V1 técnico ou formação vazios (antes de 2014/2015) . null
As correções que afetam a partida ficam registradas em problemas_qualidade.

Gols contra: no dataset, `clube` é o time que recebeu o gol no placar, e `atleta` é quem
marcou contra o próprio time. O ETL mantém assim; por isso as perguntas sobre artilheiros
deixam os gols contra de fora.

Rode de dentro da pasta scripts:  py 02_etl_carga.py
"""
import csv
import json
import os
import re
from collections import Counter, defaultdict
from datetime import datetime

from config import (ARQ_CARTOES, ARQ_ESTATISTICAS, ARQ_GOLS, ARQ_PARTIDAS, DATA_DIR, REGIAO_DO_ESTADO,
                    RESULTS_DIR, get_db)

db = get_db()
for c in ["partidas", "clubes", "classificacao"]:
    db[c].delete_many({})
log = Counter()

# Mesmo jogador registrado com dois nomes no dataset (conferido por clube e temporada)
ALIAS_ATLETAS = {"Gabriel Barbosa Almeida": "Gabriel Barbosa"}
TIPO_GOL = {"": "Normal", "Penalty": "Pênalti", "Gol Contra": "Contra"}


def ler(nome):
    with open(os.path.join(DATA_DIR, nome), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def texto(v):
    v = (v or "").strip()
    return v or None


def inteiro(v):
    v = (v or "").strip().rstrip("%")
    if v == "None":  # o dataset escreve a ausência como a palavra None
        log["E3_valor_None_em_texto"] += 1
        return None
    return int(v) if v else None


def minuto(v):
    """'90+3' -> (90, 3); '37' -> (37, 0)"""
    m = re.fullmatch(r"(\d+)(?:\+(\d+))?", v.strip())
    if m.group(2):
        log["M1_minuto_com_acrescimo"] += 1
    return int(m.group(1)), int(m.group(2) or 0)


# ---------------------------------------------------------------------------
# Estatísticas: uma linha por clube em cada partida
# ---------------------------------------------------------------------------
CAMPOS = {"chutes": "chutes", "chutes_no_alvo": "chutes_no_alvo", "posse_de_bola": "posse_de_bola",
          "passes": "passes", "precisao_passes": "precisao_passes", "faltas": "faltas",
          "cartao_amarelo": "cartoes_amarelos", "cartao_vermelho": "cartoes_vermelhos",
          "impedimentos": "impedimentos", "escanteios": "escanteios"}
estat = {}
for r in ler(ARQ_ESTATISTICAS):
    valores = {novo: inteiro(r[velho]) for velho, novo in CAMPOS.items()}
    if "%" in (r["posse_de_bola"] + r["precisao_passes"]):
        log["E2_percentual_em_texto"] += 1
    if not any(valores.values()):  # tudo zero ou vazio: o dataset não tem estatística desse jogo
        valores = None
        log["E1_estatisticas_zeradas"] += 1
    else:
        valores = {k: (0 if v is None and k not in ("posse_de_bola", "precisao_passes") else v)
                   for k, v in valores.items()}
    estat[(int(r["partida_id"]), r["clube"])] = valores

# ---------------------------------------------------------------------------
# Gols e cartões, agrupados por partida
# ---------------------------------------------------------------------------
gols, com_alias = defaultdict(list), set()
for r in ler(ARQ_GOLS):
    atleta = r["atleta"].strip()
    if atleta in ALIAS_ATLETAS:
        atleta = ALIAS_ATLETAS[atleta]
        com_alias.add(int(r["partida_id"]))
        log["A1_nome_de_atleta_unificado"] += 1
    m, a = minuto(r["minuto"])
    gols[int(r["partida_id"])].append({"clube": r["clube"], "atleta": atleta, "minuto": m, "acrescimo": a,
                                        "tipo": TIPO_GOL[r["tipo_de_gol"].strip()]})

cartoes = defaultdict(list)
for r in ler(ARQ_CARTOES):
    posicao = texto(r["posicao"])
    if posicao == "Zagueira":
        posicao = "Zagueiro"
        log["C1_posicao_corrigida"] += 1
    if not texto(r["atleta"]) or not texto(r["num_camisa"]):
        log["C2_cartao_sem_atleta_ou_camisa"] += 1
    m, a = minuto(r["minuto"])
    cartoes[int(r["partida_id"])].append({"clube": r["clube"], "cor": r["cartao"], "atleta": texto(r["atleta"]),
                                          "camisa": inteiro(r["num_camisa"]), "posicao": posicao,
                                          "minuto": m, "acrescimo": a})

# ---------------------------------------------------------------------------
# Partidas: a temporada sai da sequência de rodadas (a de 2020 foi até fevereiro de 2021)
# ---------------------------------------------------------------------------
linhas = sorted(ler(ARQ_PARTIDAS), key=lambda r: int(r["ID"]))
clubes, documentos = {}, []
temporada, rodada_anterior = None, 0
for r in linhas:
    pid, rodada = int(r["ID"]), int(r["rodata"])
    data = datetime.strptime(f"{r['data']} {r['hora']}", "%d/%m/%Y %H:%M")
    if temporada is None or rodada < rodada_anterior - 10:  # a rodada voltou para o começo
        temporada = data.year
    rodada_anterior = rodada
    problemas = []
    if data.year != temporada:
        problemas.append("temporada_atravessa_o_ano")
        log["T1_partida_jogada_no_ano_seguinte"] += 1

    gm, gv = int(r["mandante_Placar"]), int(r["visitante_Placar"])
    resultado = "mandante" if gm > gv else "visitante" if gv > gm else "empate"
    vencedor = r["mandante"] if gm > gv else r["visitante"] if gv > gm else None
    if (r["vencedor"].strip() if r["vencedor"].strip() != "-" else None) != vencedor:
        problemas.append("vencedor_diferente_do_placar")
        log["R1_vencedor_diferente_do_placar"] += 1
    if r["arena"] != r["arena"].strip():
        log["A2_arena_com_espaco"] += 1

    times = {}
    for lado, gols_lado in (("mandante", gm), ("visitante", gv)):
        clube = r[lado]
        clubes[clube] = r[f"{lado}_Estado"].strip()
        tecnico, formacao = texto(r[f"tecnico_{lado}"]), texto(r[f"formacao_{lado}"])
        if tecnico is None or formacao is None:
            log["V1_tecnico_ou_formacao_vazio"] += 1
        times[lado] = {"clube": clube, "gols": gols_lado, "tecnico": tecnico, "formacao": formacao,
                       "estatisticas": estat.get((pid, clube))}

    if pid in com_alias:
        problemas.append("atleta_com_nome_unificado")
    lista_gols = sorted(gols.get(pid, []), key=lambda g: (g["minuto"], g["acrescimo"]))
    documentos.append({
        "_id": pid, "temporada": temporada, "rodada": rodada, "data": data, "arena": texto(r["arena"]),
        "mandante": times["mandante"], "visitante": times["visitante"],
        "resultado": resultado, "vencedor": vencedor,
        "gols": lista_gols,
        "cartoes": sorted(cartoes.get(pid, []), key=lambda c: (c["minuto"], c["acrescimo"])),
        "problemas_qualidade": problemas,
    })

db.clubes.insert_many([{"_id": c, "estado": uf, "regiao": REGIAO_DO_ESTADO[uf]} for c, uf in sorted(clubes.items())])
db.partidas.insert_many(documentos)

# Índices para os filtros mais comuns das perguntas
db.partidas.create_index([("temporada", 1), ("rodada", 1)])
db.partidas.create_index("mandante.clube")
db.partidas.create_index("visitante.clube")

log["partidas_carregadas"] = len(documentos)
log["clubes_carregados"] = len(clubes)
log["gols_carregados"] = sum(len(d["gols"]) for d in documentos)
log["cartoes_carregados"] = sum(len(d["cartoes"]) for d in documentos)
for t, n in sorted(Counter(d["temporada"] for d in documentos).items()):
    log[f"partidas_{t}"] = n

# Conferência: os gols listados batem com o placar em todas as partidas a partir de 2014?
divergentes = sum(1 for d in documentos if d["temporada"] >= 2014
                  and len(d["gols"]) != d["mandante"]["gols"] + d["visitante"]["gols"])
log["partidas_2014_em_diante_com_gols_diferentes_do_placar"] = divergentes

relatorio = dict(sorted(log.items()))
with open(os.path.join(RESULTS_DIR, "relatorio_carga.json"), "w", encoding="utf-8") as f:
    json.dump(relatorio, f, indent=2, ensure_ascii=False)
for k, v in relatorio.items():
    print(f"{k:55s} {v:>7,}")