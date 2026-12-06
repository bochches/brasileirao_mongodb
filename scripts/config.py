import os
from pymongo import MongoClient

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("MONGO_DB", "brasileirao")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
RESULTS_DIR = os.path.join(BASE_DIR, "resultados")
os.makedirs(RESULTS_DIR, exist_ok=True)

ARQ_PARTIDAS = "campeonato-brasileiro-full.csv"
ARQ_ESTATISTICAS = "campeonato-brasileiro-estatisticas-full.csv"
ARQ_GOLS = "campeonato-brasileiro-gols.csv"
ARQ_CARTOES = "campeonato-brasileiro-cartoes.csv"

TEMPORADAS = range(2003, 2025)  

REGIOES = {
    "Norte": ["AC", "AM", "AP", "PA", "RO", "RR", "TO"],
    "Nordeste": ["AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"],
    "Centro-Oeste": ["DF", "GO", "MS", "MT"],
    "Sudeste": ["ES", "MG", "RJ", "SP"],
    "Sul": ["PR", "RS", "SC"],
}
REGIAO_DO_ESTADO = {uf: reg for reg, ufs in REGIOES.items() for uf in ufs}

def get_db():
    return MongoClient(MONGO_URI)[DB_NAME]