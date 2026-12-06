# Brasileirão — 22 temporadas da Série A no MongoDB

Tópicos Avançados de Banco de Dados — IFPE Campus Palmares.

## O que é o projeto?

O **Brasileirão em Dados** é um projeto desenvolvido em Python e MongoDB que analisa 22 temporadas do Campeonato Brasileiro da Série A, de 2003 a 2024.

O objetivo é investigar o que influencia os resultados das partidas e identificar padrões sobre clubes, jogadores e técnicos, utilizando dados reais armazenados em um banco de dados NoSQL.

O conjunto de dados possui 8.785 partidas e quatro arquivos CSV:
- Partidas;
- Estatísticas dos clubes em cada partida;
- Gols;
- Cartões.

As informações de gols, cartões e técnicos estão disponíveis de 2014 a 2024. As estatísticas de jogo, como posse de bola e chutes, possuem disponibilidade parcial no período de 2014 a 2023.

O projeto utiliza quatro scripts Python:
1. Criação das coleções e validações;
2. ETL para limpeza, transformação e carga dos dados;
3. Consultas para responder a 10 perguntas de negócio;
4. Experimento de desempenho com índices.

Os resultados são armazenados em arquivos JSON na pasta `resultados/`.

**Fonte dos dados:** [Brasileirão Dataset — Adão Duque](https://github.com/adaoduque/Brasileirao_Dataset).

## Estrutura do projeto

```text
atividade1/
├── data/
│   ├── campeonato-brasileiro-full.csv
│   ├── campeonato-brasileiro-estatisticas-full.csv
│   ├── campeonato-brasileiro-gols.csv
│   └── campeonato-brasileiro-cartoes.csv
│
├── resultados/
│   ├── relatorio_carga.json
│   ├── q1_mando_de_campo.json
│   ├── q2_classificacao.json
│   ├── q3_artilheiros.json
│   ├── q4_gols_por_minuto.json
│   ├── q5_goleadas.json
│   ├── q6_cartoes_por_clube.json
│   ├── q7_tecnicos.json
│   ├── q8_posse_e_chutes.json
│   ├── q9_nordeste.json
│   └── q10_viradas.json
│
└── scripts/
    ├── config.py
    ├── 01_criar_colecoes.py
    ├── 02_etl_carga.py
    ├── 03_questoes.py
    └── 04_indice.py
```

## Tecnologias utilizadas

- **Python:** leitura, tratamento e processamento dos dados.
- **MongoDB:** armazenamento dos documentos e execução das consultas.
- **PyMongo:** integração entre Python e MongoDB.
- **Pandas:** conferência independente dos resultados.
- **Aggregation Pipeline:** processamento e análise dos dados diretamente no MongoDB.

## Como executar o projeto (Windows)

### Pré-requisitos

- Python 3.10 ou superior;
- MongoDB 5.2 ou superior;
- MongoDB em execução no endereço `localhost:27017`;
- Visual Studio Code ou outro editor de código.

### 1. Clonar ou baixar o projeto

Abra o terminal na pasta do projeto.

### 2. Criar o ambiente virtual

```bash
py -m venv .venv
```

Ative o ambiente:

```bash
.venv\Scripts\activate
```

### 3. Instalar a dependência

```bash
pip install pymongo
```

### 4. Executar os scripts

Entre na pasta dos scripts:

```bash
cd scripts
```

Execute na seguinte ordem:

```bash
py 01_criar_colecoes.py
```

Cria as coleções no MongoDB e configura as validações dos documentos.

```bash
py 02_etl_carga.py
```

Realiza a limpeza, transformação e inserção dos dados no banco.

```bash
py 03_questoes.py
```

Executa as 10 consultas de negócio e salva os resultados em JSON.

```bash
py 04_indice.py
```

Executa o experimento de desempenho dos índices.

**Importante:** os scripts devem ser executados nessa ordem, pois cada etapa depende dos dados preparados pela anterior.

O banco de dados utilizado é `brasileirao`, separado do banco `cinema` utilizado no exemplo do professor.

Para configurar outro banco ou endereço de conexão, podem ser utilizadas as variáveis de ambiente `MONGO_URI` e `MONGO_DB`.

## Organização do banco de dados

O projeto utiliza três coleções principais:

| Coleção | Quantidade | Descrição |
|---|---:|---|
| `partidas` | 8.785 | Partidas, placares, estatísticas, gols e cartões. |
| `clubes` | 45 | Informações dos clubes, estados e regiões. |
| `classificacao` | 450 | Classificação dos clubes por temporada. |

### Modelagem dos documentos

Cada partida é armazenada como um documento, contendo:
- Identificação da partida;
- Temporada e rodada;
- Data e arena;
- Informações do mandante e visitante;
- Placar e resultado;
- Estatísticas dos clubes;
- Lista de gols;
- Lista de cartões;
- Problemas de qualidade identificados durante o ETL.

Gols, cartões e estatísticas são armazenados dentro do documento da partida, pois são informações diretamente relacionadas a um jogo.

A coleção `clubes` mantém os dados de estado e região separados, permitindo utilizar o operador `$lookup` quando necessário.

A coleção `classificacao` recebe os resultados calculados pela segunda consulta de negócio, utilizando `$merge`.

### Validação dos dados

O MongoDB utiliza `$jsonSchema` para estabelecer regras de validação nas coleções.

Entre as regras estão:
- Temporadas entre 2003 e 2024;
- Placar com valores inteiros não negativos;
- Resultados limitados a mandante, visitante ou empate;
- Validação dos campos de gols e cartões.

O projeto também realiza um teste de inserção de uma partida inválida para demonstrar o funcionamento das validações.

## Tratamento e qualidade dos dados

Durante o ETL, foram identificados e tratados problemas encontrados nos arquivos originais.

Entre as correções realizadas estão:

- Ajuste da temporada de 2020, que terminou em fevereiro de 2021;
- Conversão de estatísticas zeradas para `null`, quando representavam ausência de informação;
- Conversão de percentuais armazenados como texto;
- Conversão da palavra `None` para valores nulos;
- Separação dos minutos e acréscimos dos gols;
- Unificação de nomes de atletas registrados de formas diferentes;
- Correção de informações de posição e espaços desnecessários;
- Ajuste de informações de vencedor com base no placar.

As ocorrências identificadas são contabilizadas no arquivo `resultados/relatorio_carga.json`.

## As 10 perguntas de negócio

O projeto utiliza Aggregation Pipelines para responder às seguintes perguntas:

| Nº | Pergunta | Principal recurso MongoDB |
|---|---|---|
| 1 | Jogar em casa ainda é uma vantagem? | `$group`, `$avg` e `$cond` |
| 2 | Qual foi a classificação e quem foram os campeões de cada temporada? | `$unwind`, `$group`, `$setWindowFields` e `$merge` |
| 3 | Quem são os maiores artilheiros? | `$unwind`, `$group` e `$sortArray` |
| 4 | Em quais minutos acontecem mais gols? | `$bucket` |
| 5 | Quais foram as maiores goleadas? | `$abs`, `$sort` e `$limit` |
| 6 | Quais clubes recebem mais cartões por partida? | `$filter`, `$group` e `$size` |
| 7 | Quais técnicos possuem o melhor aproveitamento? | `$group` e `$sort` |
| 8 | Ter mais posse de bola significa ganhar o jogo? | `$switch` e `$facet` |
| 9 | Como os clubes do Nordeste se saem na Série A? | `$lookup` e `$group` |
| 10 | Quem marca primeiro vence? Quem mais consegue virar partidas? | `$sortArray`, `$first` e `$facet` |

### Principais resultados encontrados

- **Vantagem de jogar em casa:** os mandantes venceram 50,7% das partidas entre 2003 e 2019. Em 2020, o percentual caiu para 45,0%. Entre 2020 e 2024, ficou em 45,8%.

- **Artilharia:** Gabriel Barbosa aparece na liderança, com 112 gols entre 2014 e 2024, sendo 25 de pênalti.

- **Gols por minuto:** 23,5% dos gols ocorreram entre os minutos 76 e 90, incluindo acréscimos.

- **Maiores goleadas:** três partidas tiveram diferença de sete gols, sendo a primeira Goiás 7 x 0 Juventude, em 2003.

- **Cartões:** o Coritiba apresenta a maior média, com aproximadamente 2,88 cartões por jogo. O Corinthians apresenta a menor média, com aproximadamente 2,17.

- **Técnicos:** A. Moreira Ferreira apresenta aproveitamento de 61,2% em 152 jogos, seguido por L. Scolari, com 59,3% em 141 jogos.

- **Posse de bola:** ter mais posse não significa necessariamente vencer. Entre os jogos com estatísticas disponíveis, quem teve mais posse venceu 32,4% e perdeu 40,7% dos jogos em que houve diferença de posse e resultado.

- **Região Nordeste:** os clubes nordestinos apresentam aproveitamento de 38,9%, sem títulos no período analisado. O Fortaleza possui a melhor colocação, com um quarto lugar.

- **Primeiro gol:** quem marca primeiro vence 70,1% das partidas analisadas e perde apenas 10,1%.

## Análise de índices e desempenho

O quarto script realiza um experimento para demonstrar como os índices podem melhorar o desempenho das consultas no MongoDB.

A consulta utilizada procura partidas em que Gabriel Barbosa marcou, organizadas da mais recente para a mais antiga.

São comparados três cenários:

| Cenário | Documentos examinados | Comportamento |
|---|---:|---|
| Sem índice | 8.785 | Percorre a coleção e ordena os resultados. |
| Índice `{gols.atleta}` | 91 | Localiza os documentos do jogador, mas ainda precisa ordenar. |
| Índice `{gols.atleta, data: -1}` | 91 | Localiza os documentos e já os entrega ordenados. |

Como o campo `gols.atleta` está dentro de uma lista de documentos, o MongoDB utiliza um índice do tipo **multikey**.

O experimento utiliza `hint()` para forçar cada plano de execução e `explain("executionStats")` para analisar os documentos examinados, as entradas de índice e as etapas executadas.

## Conclusão

O projeto demonstra como o MongoDB pode ser utilizado para armazenar, organizar e analisar grandes conjuntos de dados relacionados a partidas de futebol.

Por meio das consultas, foi possível identificar padrões sobre desempenho dos clubes, artilheiros, técnicos, cartões, gols e influência de determinadas características nos resultados das partidas.

Além disso, o projeto permitiu aplicar conceitos importantes de bancos de dados NoSQL, como documentos aninhados, validação com `$jsonSchema`, Aggregation Pipeline, relacionamentos com `$lookup`, persistência de resultados com `$merge` e otimização de consultas por meio de índices.

## Limitações dos dados

- A classificação é calculada a partir dos resultados das partidas, sem considerar punições posteriores aplicadas por tribunais esportivos.
- Os nomes de jogadores e técnicos seguem os registros do dataset original, com a unificação específica de um nome de atleta.
- As estatísticas de posse de bola e chutes não estão disponíveis para todas as partidas.
- Os resultados representam associações observadas nos dados e não necessariamente relações de causa e efeito.
