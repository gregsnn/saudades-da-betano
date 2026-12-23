"""O relogio do jogo: o minuto da tela e o do modelo, quando a fonte nao manda."""

from datetime import datetime, timedelta

from modelo import ao_vivo

# Intervalo entre os dois tempos, para estimar o comeco do segundo quando o
# monitor nao viu a troca acontecer.
MINUTOS_DE_INTERVALO = 15

# Quando o minuto sai do relogio (a fonte nao manda minuto nem avisa do
# intervalo), o relogio nao sabe que o jogo parou. Passou disto de
# acrescimo no primeiro tempo, o mais provavel e que ja seja intervalo: a
# tela mostra "Intervalo" ate a hora estimada do segundo tempo, em vez de
# "45+12'". No segundo tempo, o relogio para em 90+10.
ACRESCIMO_MAXIMO_1T = 6
ACRESCIMO_MAXIMO_2T = 10


def instante(texto):
    return datetime.fromisoformat(str(texto).replace("Z", "+00:00"))


def minuto(fase, inicio, inicio_2t, agora, minuto_da_api=None, acrescimo=None):
    """
    O minuto em dois formatos: o da tela ("34'", "45+2'", "Intervalo") e o
    que modelo.ao_vivo entende ("34", "45+2", "90+3").
    """
    if fase == "antes":
        return "", "0"
    if fase == "intervalo":
        return "Intervalo", "45+2"
    if fase == "fim":
        return "Encerrado", "90+10"
    if fase == "adiado":
        return "Adiado", "0"

    if minuto_da_api is not None:
        jogados = int(minuto_da_api)
        extra = int(acrescimo or 0)
        limite = 45 if fase == "1t" else 90
        texto = f"{limite}+{extra}" if extra else str(jogados)
        return texto + "'", texto

    if fase == "1t":
        jogados = (agora - inicio).total_seconds() / 60
        limite, base = 45, 0
    else:
        comeco = inicio_2t or inicio + timedelta(
            minutes=ao_vivo.DURACAO_DO_PRIMEIRO_TEMPO + MINUTOS_DE_INTERVALO
        )
        jogados = 45 + (agora - comeco).total_seconds() / 60
        limite, base = 90, 45

    jogados = max(jogados, base)
    if fase == "1t" and jogados > limite + ACRESCIMO_MAXIMO_1T:
        return "Intervalo", "45+2"
    if fase == "2t":
        jogados = min(jogados, limite + ACRESCIMO_MAXIMO_2T)
    if jogados > limite:
        texto = f"{limite}+{int(jogados - limite)}"
    else:
        texto = str(int(jogados))
    return texto + "'", texto


# Quanto o relogio pode estar a frente do ultimo minuto que a fonte mandou. Mais
# que isto, a hora de inicio e de outro tempo ou a leitura parou: fica o dela.
ADIANTE_DA_FONTE = 6


def minuto_corrido(fase, inicio_do_tempo, minuto_da_fonte, agora):
    """
    O minuto da tela pela hora em que o tempo comecou ("34'", "45+2'"), ou None
    se nao da para confiar nela. `minuto_da_fonte`: o ultimo lido, corrido.
    """
    if fase not in ("1t", "2t") or not inicio_do_tempo:
        return None
    base = 0 if fase == "1t" else 45
    corrido = base + int((agora - instante(inicio_do_tempo)).total_seconds() // 60)
    if not minuto_da_fonte - 1 <= corrido <= minuto_da_fonte + ADIANTE_DA_FONTE:
        return None
    limite = base + 45
    return f"{limite}+{corrido - limite}'" if corrido > limite else f"{corrido}'"


def minutos_jogados(minuto_do_modelo):
    """ "67" -> 67, "45+2" -> 47, "90+10" -> 100: o minuto corrido do jogo."""
    tempo, jogados = ao_vivo.ler_minuto(minuto_do_modelo)
    return jogados if tempo == 1 else 45 + jogados
