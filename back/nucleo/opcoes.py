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
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()


def _texto(nome, padrao=None):
    return os.getenv(nome, padrao)


def _numero(nome, padrao):
    return float(os.getenv(nome, padrao))


def _inteiro(nome, padrao):
    return int(os.getenv(nome, padrao))


# A raiz do projeto (a pasta com back/ e front/) e a do back. Os dados de
# cada execucao (dados/, historico.db, cache/, logs/) moram na raiz;
# a configuracao, no back. Caminho vindo do ambiente (.env) vale como veio.
BACK = Path(__file__).resolve().parents[1]
RAIZ = BACK.parent


def _caminho(nome, padrao, base=RAIZ):
    valor = os.getenv(nome)
    return Path(valor) if valor else base / padrao


# --------------------------------------------------------------------------
# Acesso a football-data.org
# --------------------------------------------------------------------------

# O nome antigo continua valendo: quem ja tinha um .env nao precisa mexer.
# Espacos e aspas em volta saem: colar a chave no .env
# costuma trazer junto.
CHAVE_DA_API = (
    _texto("FOOTBALL_DATA_API_KEY") or _texto("API_FOOTBALL_KEY") or ""
).strip().strip("\"'") or None

# A chave da BSD (sports.bzzoiro.com). Quem colou o "Token " da pagina dela
# junto nao precisa consertar. Sem chave, a fonte fica desligada.
CHAVE_DA_BSD = (
    (_texto("BSD_API_KEY") or "").strip().strip("\"'").removeprefix("Token ").strip()
) or None

# De quanto em quanto tempo o pipeline roda (back/central.py).
# E dele que sai a validade do cache do que muda durante a temporada: a
# temporada em andamento da BSD, das planilhas e do Understat, e o
# ranking Elo. Com 80% do intervalo, cada execucao encontra o cache da
# anterior ja vencido e baixa de novo - senao rodar de 3 em 3 horas
# reaproveitaria o dado de 20 horas atras e nao adiantaria nada.
# De hora em hora desde 23/12/2026: as 2 horas de antes eram do GitHub Actions.
HORAS_ENTRE_EXECUCOES = float(os.getenv("HORAS_ENTRE_EXECUCOES", 1))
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
# enquanto a amostra e curta. Vale em "jogos equivalentes": com 13, um time
# de 13 jogos fica na metade do caminho entre o que ele mostrou e a media.
# 8 ate 02/10/2026: o modelo exagerava o quanto um jogo foge do normal da
# liga (a linha que ele punha 4+ pontos acima da taxa entregava 3 a 4 a
# menos). No backtest, 13 levou esse exagero de 3,64 para 1,98 pontos fora
# da amostra, com o log loss igual ou melhor (0,6065 -> 0,6062).
ENCOLHIMENTO_DOS_GOLS = _numero("SHRINK_K", 13)

# Escanteios e cartoes precisam de um encolhimento cinco vezes maior. Foi
# medido: com o valor dos gols, o modelo perdia para a media simples.
ENCOLHIMENTO_DOS_EXTRAS = _numero("SHRINK_EXTRAS", 30)

# Quanto do xG entra na mistura com o gol na forca do time. O otimo medido
# fica entre 0,5 e 0,65, achatado; xG puro e pior que a mistura.
PESO_DO_XG = _numero("PESO_XG", 0.5)

# Chance minima para uma opcao virar entrada destacada no painel.
CHANCE_MINIMA_DA_ENTRADA = _numero("ENTRY_MIN_PROB", 0.70)

# Estatisticas do jogo que a BSD manda quando a pagina esta completa (a
# conta da coleta; uma pagina baixada cedo demais traz 0 a 8). Jogo encerrado
# ha menos de DIAS_PARA_NOVA_TENTATIVA com menos do que isso e baixado de novo:
# em 12/10/2026 eram 157 jogos sem nenhum numero e ~110 pela metade (faltas,
# defesas, cartoes), e os bilhetes deles nunca conferiam.
ESTATISTICAS_COMPLETAS = 10
DIAS_PARA_NOVA_TENTATIVA = 3

# Jogos minimos para um time entrar no relatorio, e para as estatisticas de
# mando serem calculadas separadamente. 1 = sem filtro: o encolhimento para
# a media da liga ja cuida de quem tem poucos jogos. E o valor que o .env
# sempre usou; o padrao e o mesmo, para quem nao o define.
JOGOS_MINIMOS = _inteiro("MIN_GAMES", 1)
JOGOS_MINIMOS_POR_MANDO = _inteiro("MIN_SPLIT_GAMES", 1)


# --------------------------------------------------------------------------
# Onde as coisas ficam
# --------------------------------------------------------------------------

# As ligas de cada fonte moram em config/: as da football-data.org e as do
# BSD (as que as outras duas nao cobrem).
ARQUIVO_DE_LIGAS = _caminho("LEAGUES_FILE", "config/ligas_football_data.txt", BACK)
ARQUIVO_LIGAS_BSD = _caminho("BSD_LEAGUES_FILE", "config/ligas_bsd.txt", BACK)
BANCO = _caminho("HISTORICO_DB", "historico.db")

# O segundo disco do PC, para o backup do dia (back/copias.py). Vazia: sem copia.
OUTRO_DISCO = _texto("PASTA_DO_OUTRO_DISCO", "D:/Futebol Gols - backups")

# O que se baixa uma vez e se reaproveita: tudo dentro de cache/, uma pasta
# por fonte (ate 27/09/2026 eram cinco pastas cache_* na raiz).
CACHE_DA_API = _caminho("CACHE_DIR", "cache/football_data")
CACHE_DA_BSD = _caminho("CACHE_BSD", "cache/bsd")
CACHE_DO_FLASHSCORE = _caminho("CACHE_FLASHSCORE", "cache/flashscore")
CACHE_DO_ELO = _caminho("CACHE_ELO", "cache/elo")
CACHE_DO_MERCADO = _caminho("CACHE_MERCADO", "cache/mercado")
CACHE_DO_XG = _caminho("CACHE_XG", "cache/xg")



# Os dados do painel em JSON, um arquivo por aba (saida/dados_json.py): e o
# que o servidor entrega.
PASTA_DADOS = _caminho("PASTA_DADOS", "dados")

# Os fatores que a recalibracao automatica aplicou sobre os k do backtest.
# Ao lado do banco porque saem dele: sao as previsoes conferidas que pedem.
ARQUIVO_CALIBRACAO = BANCO.with_name("calibracao_ajustada.json")

# O que a leitura do ao vivo (servidor/leitura_ao_vivo.py) sabe de cada
# jogo do dia, para o servidor poder ser reiniciado no meio de um jogo sem
# perder a linha do tempo.
ESTADO_AO_VIVO = CACHE_DA_API / "ao_vivo_estado.json"

# De quanto em quanto tempo o ao vivo consulta a API com jogo rolando.
# Uma requisicao a BSD por leitura (servidor/placar_ao_vivo.py): ela publica de
# minuto em minuto, e ler mais vezes so gastaria a cota do dia. 30 ate 23/12/2026.
INTERVALO_AO_VIVO = _inteiro("LIVE_POLL_SECONDS", 20)

# E de quanto em quanto tempo a leitura e completa: a football-data.org (1 das 10
# requisicoes por minuto dela) e o dia da BSD, que dizem quem comecou e acabou.
LEITURA_COMPLETA = 60

# Quantos dias a frente o painel olha. Nao custa requisicao nenhuma: o
# calendario ja vem junto com o historico de cada competicao.
DIAS_A_FRENTE = _inteiro("UPCOMING_DAYS", 21)


# O dia do painel e o de Brasilia: um jogo das 20h e "de hoje" ate a
# meia-noite daqui, nao ate as 21h (a meia-noite em UTC). Todo "hoje" do
# projeto sai deste fuso.
BRASILIA = ZoneInfo("America/Sao_Paulo")
