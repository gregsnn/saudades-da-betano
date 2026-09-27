"""
Um jogo encerrado inteiro, para o modal da tela: o que o modelo previu,
cada mercado conferido, a escalacao e os desfalques de antes, e os lances e
numeros de depois.

Sai do banco (historico.db), que vem junto do ramo dados: o pipeline grava
a previsao, confere os mercados e guarda o antes (banco.guardar_antes_do_
jogo) e o depois (banco.guardar_depois_do_jogo). Nada aqui vai a rede.
"""

import json
import sqlite3
from pathlib import Path

from modelo import ao_vivo
from modelo.acompanhamento import escolher_mercados
from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS
from modelo.gols.entradas import ENTRADAS

FRASE_E_FAMILIA = {chave: (frase, familia) for familia, frase, chave in ENTRADAS}

# Os mercados que podem ir para o destaque do modal: as linhas principais de
# gols e resultado e as de cartoes, escanteios, chutes, faltas e defesas - a
# mesma escolha do card do ao vivo (acompanhamento.escolher_mercados).
DESTACAVEIS = {c for _, _, c in ao_vivo.MERCADOS_AO_VIVO} | set(MERCADOS_DOS_EXTRAS)


def _json(texto):
    return json.loads(texto) if texto else None


def _linha(conn, sql, parametros):
    """Uma linha, ou None se nao ha ou a tabela ainda nao existe (banco velho)."""
    try:
        return conn.execute(sql, parametros).fetchone()
    except sqlite3.OperationalError:
        return None


def _mercados(conn, fixture_id, casa, fora):
    try:
        linhas = conn.execute(
            "SELECT chave, prob, bateu FROM mercados WHERE fixture_id = ?",
            (fixture_id,),
        ).fetchall()
    except sqlite3.OperationalError:
        return []
    saida = []
    for chave, prob, bateu in linhas:
        # As combinadas guardam a propria frase como chave.
        frase, familia = FRASE_E_FAMILIA.get(chave, (chave, "Combinadas"))
        saida.append({
            "chave": chave,
            "rotulo": frase.format(casa=casa, fora=fora),
            "familia": familia,
            "prob": prob,
            "bateu": None if bateu is None else bool(bateu),
        })
    saida.sort(key=lambda m: -m["prob"])
    return saida


def jogo(banco, fixture_id):
    """O jogo, ou None se o banco nao conhece esse fixture_id."""
    if not Path(banco).exists():
        return None
    conn = sqlite3.connect(f"file:{Path(banco).as_posix()}?mode=ro", uri=True)
    try:
        p = _linha(conn, """
            SELECT liga, data_jogo, casa, fora, lambda_casa, lambda_fora,
                   p_casa, p_empate, p_fora, gols_casa, gols_fora, versao, arbitro,
                   escudo_casa, escudo_fora
            FROM previsoes WHERE fixture_id = ?""", (fixture_id,))
        if not p:
            return None
        (liga, data, casa, fora, lc, lf, pc, pe, pf, gc, gf, versao, arbitro,
         escudo_casa, escudo_fora) = p
        mercados = _mercados(conn, fixture_id, casa, fora)
        antes = _linha(conn, "SELECT desfalques, escalacao FROM antes_do_jogo "
                             "WHERE fixture_id = ?", (fixture_id,))
        depois = _linha(conn, "SELECT lances, estatisticas, escalacao "
                              "FROM depois_do_jogo WHERE fixture_id = ?", (fixture_id,))
        return {
            "fixture_id": fixture_id,
            "liga": liga,
            "data": data,
            "casa": casa,
            "fora": fora,
            "placar": [gc, gf] if gc is not None else None,
            "gols_esperados": [lc, lf],
            "chances": {"casa": pc, "empate": pe, "fora": pf},
            "versao": versao,
            "arbitro": arbitro,
            "escudos": [escudo_casa, escudo_fora],
            "mercados": mercados,
            "destaques": escolher_mercados(
                {m["chave"]: m["prob"] for m in mercados if m["chave"] in DESTACAVEIS}
            ),
            "desfalques": _json(antes[0]) if antes else None,
            "escalacao_prevista": _json(antes[1]) if antes else None,
            "lances": _json(depois[0]) if depois else None,
            "estatisticas": _json(depois[1]) if depois else None,
            "escalacao": _json(depois[2]) if depois else None,
        }
    finally:
        conn.close()
