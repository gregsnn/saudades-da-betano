"""
Em que pe cada bilhete esta agora, com o ao vivo por cima da conferencia
oficial: o resultado (bateu, caiu, anulado, rolando, esperando), a fase (decidido,
rolando, esperando) e quando se decidiu. E o que o card, a aba e o resumo
do dia mostram.

O pipeline grava no bilhetes.json o de quando rodou; o servidor, a cada
leitura do ao vivo, manda o de agora dos que ainda estao aguardando. Ate
29/09/2026 a tela fazia esta conta (painel/src/util/bilhetes.ts).
"""

import hashlib
from datetime import datetime

from modelo.bilhetes.niveis import forma_de, nivel_de
from modelo.conferencia_ao_vivo import avaliar


def id_do_bilhete(bilhete):
    """Um nome curto e estavel para o bilhete: o dia, a hora e o nome."""
    chave = f"{bilhete['dia']}|{bilhete['criado_em']}|{bilhete['nome']}"
    return hashlib.sha1(chave.encode("utf-8"), usedforsecurity=False).hexdigest()[:12]


def selo(bilhete):
    """A forma e o nivel (o degrau da chance), para o selo do card."""
    return {"forma": forma_de(bilhete), "nivel": nivel_de(bilhete.get("chance") or 0.0)}


def _estado_da_selecao(selecao, jogos):
    if selecao["situacao"] == "anulada":
        return "anulada"
    if selecao["situacao"] == "bateu":
        return "bateu"
    if selecao["situacao"] == "nao_bateu":
        return "caiu"
    jogo = jogos.get(selecao["fixture_id"])
    # Cancelado, adiado ou suspenso no ao vivo: ja nao vale, antes mesmo do
    # pipeline ver (banco.guardar_fora_de_jogo, de 2 em 2 horas).
    if jogo and jogo.get("fase") == "adiado":
        return "anulada"
    avaliacao = avaliar(selecao["chave"], jogo) if jogo else None
    return avaliacao["estado"] if avaliacao else "esperando"


def provisorio(bilhete, jogos):
    """Sem a conferencia oficial: ja caiu ou ja bateu pelo ao vivo? None se nao."""
    if bilhete["situacao"] != "aguardando":
        return None
    estados = [_estado_da_selecao(s, jogos) for s in bilhete["selecoes"]]
    validos = [e for e in estados if e != "anulada"]
    if not validos:
        return "anulado"
    if "caiu" in validos:
        return "caiu"
    if all(e == "bateu" for e in validos):
        return "bateu"
    return None


def _instante(texto):
    return datetime.fromisoformat(texto.replace("Z", "+00:00"))


def _comecou(selecao, jogos, agora):
    jogo = jogos.get(selecao["fixture_id"])
    if jogo:
        # Adiado nao comecou: sem isto, a multipla com um jogo adiado ficava
        # "em andamento" antes de os outros comecarem.
        return jogo.get("fase") not in ("antes", "adiado", None)
    # Sem o jogo no ao vivo, vale o horario marcado.
    return _instante(selecao["inicio"]) <= agora


def _quando_se_decidiu(bilhete, jogos):
    """
    Aproximado pelo horario dos jogos: se caiu, o inicio do primeiro jogo que
    o derrubou; se bateu, o do ultimo jogo.
    """
    caidas = [s for s in bilhete["selecoes"] if _estado_da_selecao(s, jogos) == "caiu"]
    if caidas:
        return min((s["inicio"] for s in caidas), key=_instante)
    return max((s["inicio"] for s in bilhete["selecoes"]), key=_instante)


def agora_do_bilhete(bilhete, jogos, agora):
    """
    {resultado, fase, provisorio, decidido_em, colocado, voltou} do bilhete
    com os jogos do ao vivo (`jogos`: fixture_id -> jogo do retrato) no
    instante `agora` (UTC). A banca (colocado e voltou) sai daqui para a tela
    so somar: so conta o que bateu ou caiu, e o que voltou e a aposta
    dividida pela chance (ate 30/09/2026 eram pontos, 10 por bilhete).
    Anulado e anulado: nem bateu nem caiu (a aposta volta, fora da banca e
    dos selos). Ate 30/09/2026 contava como bateu, e o card ficava verde.
    """
    ja = provisorio(bilhete, jogos)
    situacao = bilhete["situacao"]
    if situacao != "aguardando" or ja:
        fase = "decidido"
    elif any(_comecou(s, jogos, agora) for s in bilhete["selecoes"]):
        fase = "rolando"
    else:
        fase = "esperando"
    if situacao == "anulado" or ja == "anulado":
        resultado = "anulado"
    elif situacao == "bateu":
        resultado = "bateu"
    elif situacao == "nao_bateu":
        resultado = "caiu"
    else:
        resultado = ja or ("rolando" if fase == "rolando" else "esperando")
    aposta = bilhete.get("aposta") or 0.0
    contou = resultado in ("bateu", "caiu")
    chance = bilhete.get("chance")
    return {
        "resultado": resultado,
        "fase": fase,
        "provisorio": ja,
        "decidido_em": (_quando_se_decidiu(bilhete, jogos) if fase == "decidido"
                        else None),
        "colocado": aposta if contou else 0.0,
        "voltou": aposta / chance if resultado == "bateu" and chance else 0.0,
    }
