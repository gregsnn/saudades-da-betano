"""
Os bilhetes: simples e multiplas montadas com as chances do modelo, sem
dinheiro nenhum - um jogo de pontos que tambem testa as probabilidades.

Vem de dois lugares: os montados a mao (bilhetes/AAAA-MM-DD.json, por
ferramentas/bilhete.py; o Git guarda quando cada um entrou) e os que o
pipeline monta sozinho todo dia (modelo/bilhetes_automaticos/, tabela
bilhetes_automaticos do banco).

Os pontos: cada bilhete leva um valor em pontos (1, se nao disser); o que
bate devolve valor / (chance combinada), o que nao bate, 0. Uma multipla
de 25% com 10 pontos devolve 40. Se as chances do modelo estiverem certas,
cada bilhete devolve em media o proprio valor - o retorno somado tende ao
total colocado. Bem acima disso, o modelo esta sendo pessimista; bem
abaixo, otimista. E a mesma pergunta da calibracao, feita do jeito que a
gente usaria os numeros.

Regras:
  * uma selecao por jogo em cada bilhete (duas do mesmo jogo andam juntas,
    e multiplicar as chances seria mentir);
  * selecao montada depois do inicio do jogo nao vale (fica "anulada", e
    o bilhete segue com as outras);
  * a conferencia e a do banco (tabela mercados, a mesma da aba
    Desempenho): enquanto o mercado nao tem resultado, a selecao espera.

Cada selecao que falha ganha um porque, pelo xG do jogo (quando o FotMob
tem): se o xG concordava com a selecao, foi azar - o jogo deu razao ao
modelo e o placar nao; se discordava, foi leitura errada - o jogo foi
outro. Sem xG, so da para dizer se foi surpresa (chance alta) ou nao.
Somado por meses, e isso que separa a zebra do calculo errado.
"""

import json
import math
import sqlite3
from pathlib import Path

from modelo.escanteios_e_cartoes import MERCADOS_DOS_EXTRAS, ROTULOS_DOS_EXTRAS
from modelo.gols.conferencia import VERIFICADORES
from modelo.gols.do_placar import ROTULOS_DO_PLACAR
from modelo.gols.entradas import ENTRADAS
from nucleo import poisson

PASTA = Path(__file__).resolve().parent.parent / "bilhetes"
# Quanto cada par gol x cartao/escanteio anda junto, medido nas planilhas
# (ferramentas/medir_correlacoes.py): 1,2 = saem juntos 20% mais do que a
# multiplicacao diz. Sem o arquivo, tudo vale 1 (independentes).
try:
    _ARQUIVO_DE_FATORES = Path(__file__).resolve().parent / "correlacoes.json"
    FATORES = json.loads(_ARQUIVO_DE_FATORES.read_text(encoding="utf-8"))["fatores"]
except (OSError, ValueError, KeyError):
    FATORES = {}


def fator_do_par(a, b):
    return FATORES.get(f"{a}|{b}") or FATORES.get(f"{b}|{a}") or 1.0


FRASES = (
    {chave: frase for _, frase, chave in ENTRADAS}
    | ROTULOS_DO_PLACAR | ROTULOS_DOS_EXTRAS
    # Nos bilhetes, dizer qual time nao marca (e nao "um dos dois").
    | {"home_clean_sheet": "{fora} não marca", "away_clean_sheet": "{casa} não marca"}
)

ESTRUTURA = """
CREATE TABLE IF NOT EXISTS bilhetes_automaticos (
    dia     TEXT NOT NULL,
    ordem   INTEGER NOT NULL,
    bilhete TEXT NOT NULL,
    PRIMARY KEY (dia, ordem)
);
"""

MONTADOS_A_MAO = "Montados à mão"

# Varias condicoes do mesmo jogo numa selecao so ("criar aposta"): as chaves
# juntas por "+", como "home_win+over_2_5". Ela bate quando todas batem.
SEPARADOR = "+"



def partes(chave):
    return chave.split(SEPARADOR)


def _rotulo(jogo, chave):
    return FRASES.get(chave, chave).format(
        casa=jogo.get("home_short") or jogo["home"],
        fora=jogo.get("away_short") or jogo["away"],
    )


def chance_conjunta(jogo, chaves):
    """
    A chance de todas as condicoes baterem juntas. As de gols somam as
    celulas da tabela de placares - e nao multiplicam, porque no mesmo jogo
    andam juntas (mais de 2.5 e ambas marcam, por exemplo). As de cartao e
    escanteio multiplicam, corrigidas pelo fator medido de como andam juntas
    com o resto (FATORES): de cada uma, o fator mais forte com as de gol, e
    o de cada par entre elas. Continua uma aproximacao (pares, nao o
    conjunto), marcada na selecao (`aproximada`).
    """
    de_gol = [c for c in chaves if c not in MERCADOS_DOS_EXTRAS]
    de_cartao = [c for c in chaves if c in MERCADOS_DOS_EXTRAS]
    if any(not isinstance(jogo.get(c), float) for c in de_cartao):
        return 0.0
    chance = math.prod(jogo[c] for c in de_cartao)
    for i, extra in enumerate(de_cartao):
        if de_gol:
            chance *= max((fator_do_par(g, extra) for g in de_gol),
                          key=lambda f: abs(math.log(f)))
        for outro in de_cartao[i + 1:]:
            chance *= fator_do_par(extra, outro)
    if de_gol:
        matriz = poisson.matriz_de_placares(jogo["lambda_home"], jogo["lambda_away"])
        chance *= sum(
            celula
            for gc, linha in enumerate(matriz)
            for gf, celula in enumerate(linha)
            if all(VERIFICADORES[c](gc, gf, None, None) for c in de_gol)
        )
    # Nunca acima da menor das partes: o fator corrige, nao inventa.
    return min(chance, *(jogo[c] for c in de_cartao)) if de_cartao else chance


def selecao_de(jogo, chave):
    """
    Uma selecao de um jogo previsto, com a chance de agora. Chave composta
    ("home_win+over_2_5") vira uma selecao do mesmo jogo, com a chance
    conjunta da tabela de placares e o nome de cada parte.
    """
    selecao = {
        "fixture_id": int(jogo["fixture_id"]),
        "chave": chave,
        "jogo": f"{jogo['home']} x {jogo['away']}",
        "liga": jogo["league"],
        "inicio": jogo["utc_date"],
    }
    if jogo.get("home_crest") or jogo.get("away_crest"):
        selecao["escudos"] = [jogo.get("home_crest") or None,
                              jogo.get("away_crest") or None]
    if SEPARADOR not in chave:
        return {**selecao, "mercado": _rotulo(jogo, chave),
                "prob": round(float(jogo[chave]), 4)}
    pedacos = partes(chave)
    de_cartao = [c for c in pedacos if c in MERCADOS_DOS_EXTRAS]
    return {
        **selecao,
        "mercado": " + ".join(_rotulo(jogo, c) for c in pedacos),
        "prob": round(chance_conjunta(jogo, pedacos), 4),
        "partes": [{"chave": c, "mercado": _rotulo(jogo, c)} for c in pedacos],
        # Cartao ou escanteio junto com outra coisa: chance multiplicada, nao
        # conjunta de verdade.
        "aproximada": bool(de_cartao),
    }


def ler(pasta=PASTA):
    """Os bilhetes montados a mao, de todos os dias."""
    bilhetes = []
    for arquivo in sorted(Path(pasta).glob("*.json")):
        for b in json.loads(arquivo.read_text(encoding="utf-8")):
            bilhetes.append({**b, "dia": arquivo.stem, "origem": "manual"})
    return bilhetes


def _conectar(db_path):
    conn = sqlite3.connect(db_path)
    conn.executescript(ESTRUTURA)
    return conn


# Os nomes pela escada de nivel, na giria de quem aposta: barbada (60%+),
# equilibrada (40% a 60%), zebra (15% a 40%), bingo (menos de 15%). Em
# 27/09/2026 "Segura" (que dizia segura de um bilhete de 50%) virou
# equilibrada; em 28/09, "firme" e "ousada" viraram barbada e zebra. Os
# gravados com qualquer nome velho sao lidos com o novo.
RENOMEADOS = {
    "Segura": "Múltipla equilibrada",
    "Simples segura": "Simples equilibrada",
    "Simples de borda": "Simples bingo",
    "Ao vivo segura": "Ao vivo barbada",
    "Ao vivo bingo": "Ao vivo zebra",
    "Ao vivo firme": "Ao vivo barbada",
    "Ao vivo ousada": "Ao vivo zebra",
    "Simples ousada": "Simples zebra",
}


# O nome dos niveis gerados ("Simples zebra", "Ao vivo bingo"...) segue a
# chance do bilhete, nao a faixa de quando foi gravado: um de 62% e barbada
# mesmo que tenha nascido como equilibrada na escada antiga (28/09/2026).
FORMA_DO_NOME = {"Segura": "Múltipla", "Ao vivo": "Ao vivo"}


def _forma_do_nome(estrategia):
    if estrategia in FORMA_DO_NOME:
        return FORMA_DO_NOME[estrategia]
    for forma in ("Simples", "Múltipla", "Ao vivo"):
        if estrategia.startswith(forma + " ") and len(estrategia.split()) <= 4:
            return forma
    return None


def _com_nome_novo(bilhete):
    velho = bilhete.get("estrategia") or ""
    forma = _forma_do_nome(velho)
    if forma and bilhete.get("selecoes"):
        chance = math.prod(s["prob"] for s in bilhete["selecoes"])
        novo = f"{forma} {nivel_de(chance)}"
    else:
        novo = RENOMEADOS.get(velho)
    if novo and novo != velho:
        bilhete["estrategia"] = novo
        if bilhete.get("nome", "").startswith(velho):
            bilhete["nome"] = novo + bilhete["nome"][len(velho):]
    return bilhete


def ler_do_banco(db_path, dia=None):
    """Os bilhetes automaticos (de um dia, ou todos)."""
    if not Path(db_path).exists():
        return []
    conn = _conectar(db_path)
    try:
        if dia:
            linhas = conn.execute(
                "SELECT dia, bilhete FROM bilhetes_automaticos WHERE dia = ? "
                "ORDER BY ordem", (dia,),
            )
        else:
            linhas = conn.execute(
                "SELECT dia, bilhete FROM bilhetes_automaticos ORDER BY dia, ordem"
            )
        return [_com_nome_novo({**json.loads(b), "dia": d}) for d, b in linhas]
    finally:
        conn.close()


def gravar_no_banco(db_path, dia, bilhetes, acrescentar=False):
    """Grava os bilhetes do dia; `acrescentar` poe depois dos que ja estao la."""
    conn = _conectar(db_path)
    inicio = 0
    if acrescentar:
        inicio = conn.execute(
            "SELECT COUNT(*) FROM bilhetes_automaticos WHERE dia = ?", (dia,)
        ).fetchone()[0]
    with conn:
        for ordem, b in enumerate(bilhetes, start=inicio):
            conn.execute(
                "INSERT OR REPLACE INTO bilhetes_automaticos VALUES (?, ?, ?)",
                (dia, ordem, json.dumps(b, ensure_ascii=False)),
            )
    conn.close()


def _uma(conn, sql, parametros):
    try:
        return conn.execute(sql, parametros).fetchone()
    except sqlite3.OperationalError:  # tabela que o banco velho nao tem
        return None


def _do_banco(db_path, pares):
    """(fixture_id, chave) -> bateu, e fixture_id -> (placar, xg)."""
    if not pares or not Path(db_path).exists():
        return {}, {}
    conn = sqlite3.connect(db_path)
    try:
        resultados = {}
        simples = {(f, parte) for f, chave in pares for parte in partes(chave)}
        for fixture_id, chave in simples:
            linha = _uma(
                conn, "SELECT bateu FROM mercados WHERE fixture_id = ? AND chave = ?",
                (fixture_id, chave),
            )
            resultados[(fixture_id, chave)] = (
                None if not linha or linha[0] is None else bool(linha[0])
            )
        jogos = {}
        for fixture_id in {f for f, _ in pares}:
            placar = _uma(conn, "SELECT gols_casa, gols_fora FROM previsoes "
                                "WHERE fixture_id = ?", (fixture_id,))
            depois = _uma(conn, "SELECT estatisticas FROM depois_do_jogo "
                                "WHERE fixture_id = ?", (fixture_id,))
            estatisticas = json.loads(depois[0]) if depois and depois[0] else None
            jogos[fixture_id] = (placar, (estatisticas or {}).get("xg"))
        return resultados, jogos
    finally:
        conn.close()


def _bateu(resultados, fixture_id, chave):
    """Uma composta bate se todas as partes batem; cai se uma cai."""
    lidos = [resultados.get((fixture_id, parte)) for parte in partes(chave)]
    if any(r is False for r in lidos):
        return False
    if all(r is True for r in lidos):
        return True
    return None


def _situacao(selecao, criado_em, bateu):
    # Os dois em UTC; os 19 primeiros caracteres (ate os segundos) comparam
    # certo mesmo com milissegundos num e nao no outro. A selecao ao vivo e
    # montada com o jogo rolando de proposito: ela nao se anula.
    if selecao["inicio"][:19] <= criado_em[:19] and not selecao.get("ao_vivo"):
        return "anulada"
    if bateu is None:
        return "aguardando"
    return "bateu" if bateu else "nao_bateu"


def _xg_concordava(chave, xc, xf):
    """
    O xG do jogo concordava com a selecao? True, False, ou None quando ficou
    no meio. As margens sao largas de proposito: so conta o que o xG mostra
    com folga.
    """
    total, diferenca, menor = xc + xf, xc - xf, min(xc, xf)
    regras = {
        "home_win": (diferenca >= 0.4, diferenca <= 0),
        "away_win": (-diferenca >= 0.4, -diferenca <= 0),
        "home_or_draw": (diferenca >= -0.2, diferenca <= -0.6),
        "draw_or_away": (diferenca <= 0.2, diferenca >= 0.6),
        "no_draw": (abs(diferenca) >= 0.6, abs(diferenca) <= 0.2),
        "draw": (abs(diferenca) <= 0.3, abs(diferenca) >= 0.8),
        "over_1_5": (total >= 1.8, total <= 1.3),
        "over_2_5": (total >= 2.7, total <= 2.2),
        "over_3_5": (total >= 3.7, total <= 3.0),
        "under_1_5": (total <= 1.2, total >= 1.7),
        "under_2_5": (total <= 2.2, total >= 2.8),
        "under_3_5": (total <= 3.0, total >= 3.6),
        "btts": (menor >= 0.8, menor <= 0.4),
        "btts_nao": (menor <= 0.5, menor >= 0.9),
        "home_scores": (xc >= 1.0, xc <= 0.5),
        "away_scores": (xf >= 1.0, xf <= 0.5),
        "home_clean_sheet": (xf <= 0.5, xf >= 1.0),
        "away_clean_sheet": (xc <= 0.5, xc >= 1.0),
    }
    if chave not in regras:
        return None
    sim, nao = regras[chave]
    return True if sim else False if nao else None


def por_que_falhou(selecao, placar, xg):
    """(tipo, texto) de uma selecao que nao bateu: azar, leitura, indefinido, sem_xg."""
    gols = f" ({placar[0]}x{placar[1]})" if placar and placar[0] is not None else ""
    if xg:
        xc, xf = xg
        numeros = f"xG {xc:.1f} × {xf:.1f}".replace(".", ",")
        concordava = _xg_concordava(selecao["chave"], xc, xf)
        if concordava is True:
            return "azar", (f"Azar: pelo {numeros}, o jogo deu razão ao modelo; "
                            f"o placar{gols}, não.")
        if concordava is False:
            return "leitura", f"Leitura errada: pelo {numeros}, o jogo foi outro{gols}."
        return "indefinido", (f"Jogo equilibrado no {numeros}{gols}: "
                              "nem azar claro, nem erro claro.")
    chance = f"{selecao['prob']:.0%}"
    if selecao["prob"] >= 0.65:
        return "sem_xg", f"Surpresa: tinha {chance} de chance{gols}. Sem xG deste jogo."
    return "sem_xg", f"Dentro do esperado: tinha {chance}{gols}. Sem xG deste jogo."


def conferir(bilhetes, db_path):
    """Cada bilhete com a situacao de cada selecao, a chance, os pontos e o porque."""
    pares = {(s["fixture_id"], s["chave"]) for b in bilhetes for s in b["selecoes"]}
    resultados, jogos = _do_banco(db_path, pares)
    conferidos = []
    for b in bilhetes:
        selecoes = []
        for s in b["selecoes"]:
            situacao = _situacao(
                s, b["criado_em"], _bateu(resultados, s["fixture_id"], s["chave"])
            )
            selecao = {**s, "situacao": situacao}
            if situacao == "nao_bateu":
                placar, xg = jogos.get(s["fixture_id"], (None, None))
                # Na composta, o porque e o da primeira parte que caiu.
                caiu = next(
                    (p for p in s.get("partes") or []
                     if resultados.get((s["fixture_id"], p["chave"])) is False),
                    None,
                )
                tipo, texto = por_que_falhou(
                    {**s, "chave": caiu["chave"]} if caiu else s, placar, xg
                )
                if caiu:
                    texto = f"Caiu em «{caiu['mercado']}». {texto}"
                selecao["motivo_tipo"], selecao["motivo"] = tipo, texto
            selecoes.append(selecao)
        validas = [s for s in selecoes if s["situacao"] != "anulada"]
        chance = math.prod(s["prob"] for s in validas) if validas else None
        situacoes = {s["situacao"] for s in validas}
        if not validas:
            situacao = "anulado"
        elif "nao_bateu" in situacoes:
            situacao = "nao_bateu"
        elif "aguardando" in situacoes:
            situacao = "aguardando"
        else:
            situacao = "bateu"
        valor = float(b.get("valor", 1))
        conferidos.append({
            "nome": b["nome"],
            "estrategia": b.get("estrategia"),
            "tipo": b.get("tipo"),
            "origem": b.get("origem", "manual"),
            "valor": valor,
            "dia": b["dia"],
            "criado_em": b["criado_em"],
            "comentario": b.get("comentario"),
            "selecoes": selecoes,
            "chance": chance,
            "situacao": situacao,
            # Quantas selecoes falharam: "caiu por uma" tambem e informacao.
            "falharam": sum(s["situacao"] == "nao_bateu" for s in selecoes),
            "pontos": (valor / chance if situacao == "bateu" else 0.0)
            if situacao in ("bateu", "nao_bateu") else None,
        })
    return conferidos


def _placar(conferidos):
    fechados = [b for b in conferidos if b["pontos"] is not None]
    # Variancia do retorno de um bilhete de valor v e chance p: v^2 (1-p)/p.
    variancia = sum(
        b["valor"] ** 2 * (1 - b["chance"]) / b["chance"] for b in fechados
    )
    return {
        "bilhetes": len(conferidos),
        "conferidos": len(fechados),
        "bateram": sum(b["situacao"] == "bateu" for b in fechados),
        "bateram_esperado": sum(b["chance"] for b in fechados),
        "pontos": sum(b["pontos"] for b in fechados),
        # Com as chances certas, cada bilhete devolve o proprio valor.
        "pontos_esperados": sum(b["valor"] for b in fechados),
        "desvio": math.sqrt(variancia),
    }


def resumo(conferidos):
    """
    O placar geral (retorno contra o total colocado, com o desvio que a
    sorte explica), as selecoes e o porque de cada falha.
    """
    selecoes = [
        s for b in conferidos for s in b["selecoes"]
        if s["situacao"] in ("bateu", "nao_bateu")
    ]
    falhas = [s for s in selecoes if s["situacao"] == "nao_bateu"]
    return {
        **_placar(conferidos),
        "selecoes": len(selecoes),
        "selecoes_bateram": sum(s["situacao"] == "bateu" for s in selecoes),
        "selecoes_esperado": sum(s["prob"] for s in selecoes),
        "falhas": {
            tipo: sum(s.get("motivo_tipo") == tipo for s in falhas)
            for tipo in ("azar", "leitura", "indefinido", "sem_xg")
        },
        "faixas": _faixas_das_selecoes(selecoes),
    }


def _faixas_das_selecoes(selecoes):
    """
    As selecoes conferidas por faixa de chance (de 10 em 10 pontos): o que
    o sistema disse contra o que bateu. E o placar de "errar so o
    esperado": das de 70%, umas 70% batem; das de 10%, uma em dez.
    """
    por_faixa = {}
    for s in selecoes:
        faixa = min(int(s["prob"] * 10), 9)
        por_faixa.setdefault(faixa, []).append(s)
    return [
        {
            "faixa": f"{faixa * 10}% a {faixa * 10 + 10}%",
            "selecoes": len(grupo),
            "previsto": sum(s["prob"] for s in grupo) / len(grupo),
            "bateu": sum(s["situacao"] == "bateu" for s in grupo) / len(grupo),
        }
        for faixa, grupo in sorted(por_faixa.items())
    ]


# --------------------------------------------------------------------------
# Aprender: onde as chances se sustentam e onde nao
# --------------------------------------------------------------------------
#
# Antes de MINIMO_PARA_JULGAR conferencias, nada e julgado: e rodizio puro.
# Depois, o veredito so sai quando a diferenca passa de dois desvios - o
# que a sorte explica fica "dentro do esperado". Mexer no que se aposta por
# causa de dois dias ruins e o vicio que isto existe para evitar.

MINIMO_PARA_JULGAR = 30


def _veredito(conferidos, diferenca, desvio):
    if conferidos < MINIMO_PARA_JULGAR:
        return "aprendendo"
    if desvio and abs(diferenca) > 2 * desvio:
        return "acima" if diferenca > 0 else "abaixo"
    return "dentro do esperado"


# A escada de nivel pela chance do bilhete (a mesma do selo do card, em
# painel/src/componentes/CartaoDoBilhete.tsx): barbada, equilibrada, zebra,
# bingo. E a forma: simples, multipla, ao vivo.
NIVEIS = ((0.60, "barbada"), (0.40, "equilibrada"), (0.15, "zebra"), (0.0, "bingo"))
FORMAS = {"simples": "simples", "segura": "múltipla", "arriscada": "múltipla",
          "ao_vivo": "ao vivo"}


def nivel_de(chance):
    """O degrau da escada: "barbada", "equilibrada", "zebra" ou "bingo"."""
    return next(n for minimo, n in NIVEIS if chance >= minimo)


def tag_de(bilhete):
    """O selo do bilhete: "simples · equilibrada", "ao vivo · barbada"..."""
    forma = FORMAS.get(bilhete.get("tipo")) or (
        "múltipla" if len(bilhete["selecoes"]) > 1 else "simples")
    return f"{forma} · {nivel_de(bilhete.get('chance') or 0.0)}"


def por_tag(conferidos):
    """
    O placar da tela, por selo (forma e nivel) em vez de nome: cada linha e
    um nivel de risco com a mesma chance - o que se mede -, as estrategias
    bingo somam juntas e cada linha chega aos 30 do veredito antes. O
    rodizio segue por estrategia (por_estrategia).
    """
    grupos = {}
    for b in conferidos:
        grupos.setdefault(tag_de(b), []).append(b)
    ordem = {f"{forma} · {nivel}": (i, j)
             for i, forma in enumerate(("simples", "múltipla", "ao vivo"))
             for j, (_, nivel) in enumerate(NIVEIS)}
    saida = []
    for tag in sorted(grupos, key=lambda t: ordem.get(t, (9, 9))):
        placar = _placar(grupos[tag])
        placar["veredito"] = _veredito(
            placar["conferidos"], placar["pontos"] - placar["pontos_esperados"],
            placar["desvio"],
        )
        saida.append({"estrategia": tag, **placar})
    return saida


def por_estrategia(conferidos):
    """
    O placar de cada estrategia, com o veredito: o retorno contra o total
    colocado, julgado so depois de MINIMO_PARA_JULGAR bilhetes e so fora de
    dois desvios. E o que ordena o rodizio (bilhetes_automaticos.multiplas._em_rodizio).
    """
    def nome(b):
        return b["estrategia"] or MONTADOS_A_MAO

    grupos = {n: [b for b in conferidos if nome(b) == n]
              for n in sorted({nome(b) for b in conferidos})}
    saida = []
    for n, lista in grupos.items():
        placar = _placar(lista)
        placar["veredito"] = _veredito(
            placar["conferidos"], placar["pontos"] - placar["pontos_esperados"],
            placar["desvio"],
        )
        saida.append({"estrategia": n, **placar})
    return saida


# A familia de cada mercado, para a calibracao por familia.
_MARGEM = {"home_win_by_2", "away_win_by_2", "home_win_by_1", "away_win_by_1",
           "home_not_lose_by_2", "away_not_lose_by_2", "decided_by_1",
           "total_2_or_3", "draw_with_goals"}
_DO_TIME = {"home_over_1_5", "away_over_1_5", "home_over_2_5", "away_over_2_5",
            "home_under_1_5", "away_under_1_5"}
_RESULTADO = {"home_win", "draw", "away_win", "home_or_draw", "draw_or_away",
              "no_draw"}


_FAMILIAS_DOS_EXTRAS = {
    "cartoes": "Cartões", "escanteios": "Escanteios", "chutes": "Chutes",
    "chutes_no_gol": "Chutes no gol", "faltas": "Faltas", "defesas": "Defesas",
}


def familia_de(chave):
    extra = MERCADOS_DOS_EXTRAS.get(chave)
    if extra:
        return _FAMILIAS_DOS_EXTRAS[extra[0]]
    if chave.startswith(("ht_", "sh_")) or chave == "gol_nos_dois_tempos":
        return "Primeiro e segundo tempo"
    if chave in _MARGEM:
        return "Margem e handicap"
    if chave in _DO_TIME:
        return "Gols de cada time"
    if chave in _RESULTADO:
        return "Resultado"
    if chave in VERIFICADORES and " " not in chave:
        return "Gols"
    return "Combinadas"


def calibracao_por_familia(db_path):
    """
    Cada familia de mercado, com todos os mercados conferidos do banco (nao
    so os dos bilhetes): quantos, a chance media prevista, quanto aconteceu
    e o veredito - o que diz onde o modelo erra, familia por familia.
    """
    if not Path(db_path).exists():
        return []
    conn = sqlite3.connect(db_path)
    try:
        linhas = conn.execute(
            "SELECT fixture_id, chave, prob, bateu FROM mercados "
            "WHERE bateu IS NOT NULL"
        ).fetchall()
        try:
            antigas = {
                familia: (n, sp, sy, sq) for familia, n, sp, sy, sq in conn.execute(
                    "SELECT familia, n, soma_prob, soma_bateu, soma_quadrados "
                    "FROM familias_antigas")
            }
        except sqlite3.OperationalError:
            antigas = {}
    except sqlite3.OperationalError:
        return []
    finally:
        conn.close()
    por_familia = {}
    for fixture_id, chave, prob, bateu in linhas:
        por_familia.setdefault(familia_de(chave), []).append((fixture_id, prob, bateu))
    saida = []
    for familia in sorted(set(por_familia) | set(antigas)):
        trios = por_familia.get(familia, [])
        velho_n, velho_p, velho_y, velho_q = antigas.get(familia, (0, 0.0, 0.0, 0.0))
        n = len(trios) + velho_n
        previsto = (sum(p for _, p, _ in trios) + velho_p) / n
        aconteceu = (sum(b for _, _, b in trios) + velho_y) / n
        # O desvio somado jogo a jogo: os mercados do mesmo jogo andam juntos
        # (mais de 1.5 e mais de 2.5 batem juntos), e trata-los como
        # independentes acusaria erro onde e so sorte.
        por_jogo = {}
        for fixture_id, p, b in trios:
            por_jogo[fixture_id] = por_jogo.get(fixture_id, 0.0) + (b - p)
        desvio = math.sqrt(sum(d * d for d in por_jogo.values()) + velho_q) / n
        saida.append({
            "familia": familia, "mercados": n, "previsto": previsto,
            "aconteceu": aconteceu,
            "veredito": _veredito(n, aconteceu - previsto, desvio),
        })
    return saida


# --------------------------------------------------------------------------
# A banca
# --------------------------------------------------------------------------
#
# O termometro do modelo, em pontos (regras de 27/09/2026, no lugar das do
# piso de 10 e da perda em dobro, que deixavam a banca parada no piso e
# crescendo com bilhete de graca):
#   * comeca em BANCA_INICIAL;
#   * cada bilhete aposta FRACAO_POR_BILHETE da banca do comeco do dia (1
#     ponto com a banca em 1.000) - os ao vivo tambem;
#   * bateu: volta a aposta dividida pela chance do bilhete (a "odd justa"
#     do proprio modelo); perdeu: perde a aposta; anulado: nada muda.
#
# Nao quebra: a aposta e uma fatia do que ha, e o pior dia imaginavel tira
# uns 7%. Nao dispara: pagando a odd do proprio modelo, um modelo calibrado
# deixa a banca andando em volta de 1.000 - simulado com o volume de um dia
# de ~75 bilhetes, 90% dos casos entre 763 e 1.288 em 90 dias; otimista em 3
# pontos, ela cai para ~360. Subindo, o modelo acertou mais do que prometeu;
# caindo, prometeu demais. Com 0,25% por bilhete ela balancava demais (37%
# de queda tipica mesmo calibrada) e misturava sorte com erro.
#
# A banca NAO entra na escolha dos bilhetes (modelo/bilhetes_automaticos):
# ela mede o modelo; um gerador que a perseguisse mudaria o que ela mede.

BANCA_INICIAL = 1000.0
FRACAO_POR_BILHETE = 0.001


def aplicar_banca(conferidos):
    """
    Anda dia a dia pelos bilhetes: marca em cada um a aposta (`aposta`) e
    quanto a banca mudou com ele (`movimento`; None enquanto aguarda), e
    devolve {atual, inicial, maior, menor, fracao, historico}.
    """
    saldo = maior = menor = BANCA_INICIAL
    historico = []
    for dia in sorted({b["dia"] for b in conferidos}):
        aposta = round(saldo * FRACAO_POR_BILHETE, 4)
        for b in sorted((b for b in conferidos if b["dia"] == dia),
                        key=lambda b: b["criado_em"]):
            b["aposta"] = aposta
            if b["situacao"] == "bateu" and b.get("chance"):
                b["movimento"] = aposta / b["chance"] - aposta
            elif b["situacao"] == "nao_bateu":
                b["movimento"] = -aposta
            elif b["situacao"] == "anulado":
                b["movimento"] = 0.0
            else:
                b["movimento"] = None
            saldo += b["movimento"] or 0.0
        maior, menor = max(maior, saldo), min(menor, saldo)
        historico.append({"dia": dia, "banca": round(saldo, 2)})
    return {"atual": round(saldo, 2), "inicial": BANCA_INICIAL,
            "maior": round(maior, 2), "menor": round(menor, 2),
            "fracao": FRACAO_POR_BILHETE, "historico": historico}


def jogos_em_bilhetes(db_path, pasta=PASTA):
    """Os fixture_id de todos os bilhetes: os mercados deles ficam linha a linha."""
    return {s["fixture_id"] for b in ler(pasta) + ler_do_banco(db_path)
            for s in b["selecoes"]}


def _completar_escudos(conferidos, db_path):
    """O escudo que a selecao nao guardou (bilhete antigo), da previsao."""
    from modelo import banco

    faltando = {s["fixture_id"] for b in conferidos for s in b["selecoes"]
                if not s.get("escudos")}
    escudos = banco.escudos_dos_jogos(db_path, faltando) if faltando else {}
    for b in conferidos:
        for s in b["selecoes"]:
            if not s.get("escudos") and s["fixture_id"] in escudos:
                s["escudos"] = escudos[s["fixture_id"]]


def montar_arquivo(db_path=None, pasta=PASTA):
    """O conteudo de dados/bilhetes.json: o resumo e os bilhetes, do mais novo."""
    from nucleo import opcoes

    db_path = db_path or opcoes.BANCO
    conferidos = conferir(ler(pasta) + ler_do_banco(db_path), db_path)
    _completar_escudos(conferidos, db_path)
    from modelo import historias

    for b in conferidos:
        b["titulo"] = historias.titulo(b)
    banca = aplicar_banca(conferidos)
    return {
        "banca": banca,
        "familias": calibracao_por_familia(db_path),
        "resumo": resumo(conferidos),
        # Por selo, na tela (por_tag); o rodizio usa por_estrategia.
        "estrategias": por_tag(conferidos),
        "bilhetes": sorted(conferidos, key=lambda b: b["criado_em"], reverse=True),
    }
