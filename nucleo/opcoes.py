"""
Tudo que se configura no projeto, num lugar so.

Antes disto, vinte e uma chamadas a `os.getenv` estavam espalhadas por seis
arquivos, e duas delas liam a MESMA variavel em lugares diferentes -
`HALF_LIFE_DAYS` no coletor e no backtest, `ENTRY_MIN_PROB` na previsao e no
backtest. Enquanto os dois valores batem ninguem percebe; no dia em que um
mudar, o backtest passa a medir um modelo que nao e o que roda.

Agora ha uma definicao por opcao e todo mundo importa daqui.

As variaveis vem do arquivo `.env`, que fica fora do controle de versao
porque guarda a chave da API.
"""

import os
from datetime import datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _texto(nome, padrao=None):
    return os.getenv(nome, padrao)


def _numero(nome, padrao):
    return float(os.getenv(nome, padrao))


def _inteiro(nome, padrao):
    return int(os.getenv(nome, padrao))


def _caminho(nome, padrao):
    return Path(os.getenv(nome, padrao))


# --------------------------------------------------------------------------
# Acesso a football-data.org
# --------------------------------------------------------------------------

# O nome antigo continua valendo: quem ja tinha um .env nao precisa mexer.
# Espacos e aspas em volta saem: colar a chave num campo (o secret do GitHub)
# costuma trazer junto.
CHAVE_DA_API = (
    _texto("FOOTBALL_DATA_API_KEY") or _texto("API_FOOTBALL_KEY") or ""
).strip().strip("\"'") or None

# De quanto em quanto tempo o pipeline roda (.github/workflows/atualizar.yml).
# E dele que sai a validade do cache do que muda durante a temporada: a
# temporada em andamento do FotMob, das planilhas e do Understat, e o
# ranking Elo. Com 80% do intervalo, cada execucao encontra o cache da
# anterior ja vencido e baixa de novo - senao rodar de 3 em 3 horas
# reaproveitaria o dado de 20 horas atras e nao adiantaria nada.
HORAS_ENTRE_EXECUCOES = float(os.getenv("HORAS_ENTRE_EXECUCOES", 3))
VALIDADE_DO_CACHE = timedelta(hours=0.8 * HORAS_ENTRE_EXECUCOES)

# Temporada em que a coleta comeca. Temporada de futebol e identificada pelo
# ano de inicio, entao em janeiro ainda estamos na temporada do ano passado.
_hoje = datetime.now()
TEMPORADA_ATUAL = _inteiro(
    "FOOTBALL_DATA_SEASON",
    _texto("API_FOOTBALL_SEASON") or (_hoje.year if _hoje.month >= 7
                                      else _hoje.year - 1),
)

# Quantas temporadas anteriores entram alem da atual.
TEMPORADAS_ANTERIORES = _inteiro("SEASONS_BACK", 2)

# O plano gratuito permite 10 requisicoes por minuto.
REQUISICOES_POR_MINUTO = _inteiro("REQUESTS_PER_MINUTE", 10)


# --------------------------------------------------------------------------
# O modelo
# --------------------------------------------------------------------------

# Meia-vida do peso de um jogo. Com 365, o jogo de um ano atras vale metade
# do de hoje. Mais curto reage rapido a mudanca de elenco e fica nervoso;
# mais longo e estavel e demora a notar que o time mudou.
#
# Os dois valores abaixo foram "escolhidos a olho", como o README admitia -
# ate serem calibrados por busca em grade no log loss (7.286 jogos, metade
# treino/metade teste, walk-forward). A meia-vida nao mostrou sinal (a grade
# inteira ficou dentro de 1% de si mesma); o encolhimento sim, de forma
# consistente em toda a grade: 8 bate 6 isolado, +0,22% de log loss no teste
# nunca visto. Ficou so ele mudado - mudar os dois juntos teria sido
# atribuir a meia-vida um credito que a medicao nao deu a ela.
MEIA_VIDA_EM_DIAS = _numero("HALF_LIFE_DAYS", 365)

# Quanto a forca de um time e puxada de volta para a media do campeonato
# enquanto a amostra e curta. Vale em "jogos equivalentes": com 8, um time
# de 8 jogos fica na metade do caminho entre o que ele mostrou e a media.
ENCOLHIMENTO_DOS_GOLS = _numero("SHRINK_K", 8)

# Escanteios e cartoes precisam de um encolhimento cinco vezes maior. Foi
# medido: com o valor dos gols, o modelo perdia para a media simples.
ENCOLHIMENTO_DOS_EXTRAS = _numero("SHRINK_EXTRAS", 30)

# Quanto do xG entra na mistura com o gol na forca do time. O otimo medido
# fica entre 0,5 e 0,65, achatado; xG puro e pior que a mistura.
PESO_DO_XG = _numero("PESO_XG", 0.5)

# Chance minima para uma opcao virar entrada destacada no painel.
CHANCE_MINIMA_DA_ENTRADA = _numero("ENTRY_MIN_PROB", 0.70)

# Jogos minimos para um time entrar no relatorio, e para as estatisticas de
# mando serem calculadas separadamente. 1 = sem filtro: o encolhimento para
# a media da liga ja cuida de quem tem poucos jogos. E o valor que o .env
# sempre usou; o padrao precisa ser o mesmo, porque no GitHub Actions nao
# existe .env.
JOGOS_MINIMOS = _inteiro("MIN_GAMES", 1)
JOGOS_MINIMOS_POR_MANDO = _inteiro("MIN_SPLIT_GAMES", 1)


# --------------------------------------------------------------------------
# Onde as coisas ficam
# --------------------------------------------------------------------------

ARQUIVO_DE_LIGAS = _caminho("LEAGUES_FILE", "leagues.txt")
# As ligas da terceira fonte (FotMob), que as outras duas nao cobrem.
ARQUIVO_LIGAS_FOTMOB = _caminho("FOTMOB_LEAGUES_FILE", "ligas_fotmob.txt")
PAGINA = _caminho("OUTPUT_HTML", "jogos.html")
BANCO = _caminho("HISTORICO_DB", "historico.db")
# CSV de previsoes e entradas, sobrescrito a cada execucao. Existe para
# quem quiser olhar o historico sem abrir o SQLite - e para nao depender
# de alguem lembrar de exportar na mao, que e o que acontecia antes.
PASTA_EXPORTACOES = _caminho("EXPORT_DIR", "exportacoes")

CACHE_DA_API = _caminho("CACHE_DIR", "cache")
CACHE_DAS_PLANILHAS = _caminho("CACHE_MERCADO", "cache_mercado")
CACHE_DO_XG = _caminho("CACHE_XG", "cache_xg")
CACHE_DO_FOTMOB = _caminho("CACHE_FOTMOB", "cache_fotmob")
CACHE_DO_ELO = _caminho("CACHE_ELO", "cache_elo")

# A aba Ao vivo le este arquivo, que o acompanhar.py reescreve a cada
# leitura. Precisa ficar na mesma pasta do jogos.html: a pagina o carrega
# pelo nome, sem caminho.
ARQUIVO_AO_VIVO = PAGINA.with_name("ao_vivo.js")

# Os dados do painel em JSON, um arquivo por aba (saida/dados_json.py): e o
# que o servidor entrega.
PASTA_DADOS = PAGINA.with_name("dados")

# Os fatores que a recalibracao automatica aplicou sobre os k do backtest.
# Ao lado do banco porque saem dele: sao as previsoes conferidas que pedem.
ARQUIVO_CALIBRACAO = BANCO.with_name("calibracao_ajustada.json")

# O que o acompanhar.py sabe de cada jogo do dia, para poder ser reiniciado
# no meio de um jogo sem perder a linha do tempo.
ESTADO_AO_VIVO = CACHE_DA_API / "ao_vivo_estado.json"

# De quanto em quanto tempo o acompanhar.py consulta a API com jogo rolando.
# Uma requisicao por leitura: 60 segundos gasta 1 das 10 por minuto do
# plano gratuito, e o atualizar.py pode rodar junto sem estourar.
INTERVALO_AO_VIVO = _inteiro("LIVE_POLL_SECONDS", 60)

# Quantos dias a frente o painel olha. Nao custa requisicao nenhuma: o
# calendario ja vem junto com o historico de cada competicao.
DIAS_A_FRENTE = _inteiro("UPCOMING_DAYS", 21)
