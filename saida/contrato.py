"""
O contrato dos dados do painel: o formato de cada arquivo de dados/ e do
/api/ao-vivo, descrito uma vez so, aqui.

Tres coisas saem daqui:

  * o pipeline confere cada arquivo contra o contrato antes de gravar
    (saida/dados_json.py) - um campo que sumir ou mudar de tipo derruba a
    execucao com o nome do campo, em vez de publicar um arquivo que quebra
    a tela;
  * os tipos da tela (painel/src/api/contrato.ts) sao gerados daqui:
    ferramentas/contrato.py grava o JSON Schema em painel/src/api/, e o
    `npm run contrato` transforma em TypeScript;
  * o GitHub confere se os dois estao em dia a cada envio.

Os nomes das classes sao os nomes dos tipos na tela. Campo novo que a tela
nao usa pode existir no JSON sem estar aqui (extra="ignore"); campo que a
tela usa precisa estar.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, create_model


class Modelo(BaseModel):
    model_config = ConfigDict(extra="ignore")


Confianca = Literal["alta", "media", "baixa"]

# ------------------------------------------------------------------ meta.json


class CampeonatoDoMenu(Modelo):
    liga: str
    curto: str | None = None
    n: int


class CampeonatosDoMenu(Modelo):
    jogos: list[CampeonatoDoMenu]
    resultados: list[CampeonatoDoMenu]
    revisao: list[CampeonatoDoMenu]


class Meta(Modelo):
    formato: int
    atualizado_em: str
    jogos: int
    ligas: int
    ignorados: int
    # Os campeonatos de cada aba, prontos para o menu: sem eles, o menu (que
    # esta em toda tela) baixava o jogos.json inteiro (6 MB) so para conta-los.
    campeonatos: CampeonatosDoMenu | None = None


# ----------------------------------------------------------------- jogos.json


class Destaque(Modelo):
    market: str
    chave: str
    prob: float
    delta: float | None = None
    base: float | None = None


class Intervalo(Modelo):
    lo: float
    hi: float
    largura: float


class JogoDaForma(Modelo):
    resultado: Literal["V", "E", "D"]
    adversario: str
    mando: Literal["casa", "fora"]
    gols_time: int
    gols_adversario: int
    data: str
    colocacao_adversario: int | None = None


class Sequencia(Modelo):
    tipo: str
    contagem: int


class Arbitro(Modelo):
    nome: str
    jogos: int
    fator: float


class Extra(Modelo):
    casa: float
    fora: float
    total: float
    linhas: dict[str, float]
    arbitro: Arbitro | None = None


class Extras(Modelo):
    escanteios: Extra | None = None
    cartoes: Extra | None = None


class Desfalque(Modelo):
    jogador: str
    motivo: Literal["lesao", "suspensao", "outro"]
    volta: str | None = None


class Desfalques(Modelo):
    casa: list[Desfalque]
    fora: list[Desfalque]


class TimeEscalado(Modelo):
    formacao: str | None = None
    titulares: list[str]


class Escalacao(Modelo):
    """A do FotMob: provavel (prevista), ultima (a do jogo anterior) ou confirmada."""

    tipo: Literal["provavel", "ultima", "confirmada"]
    casa: TimeEscalado
    fora: TimeEscalado


class Jogo(Modelo):
    fixture_id: int
    utc_date: str
    league: str
    league_code: str
    league_curto: str
    league_nome: str
    home: str
    away: str
    home_short: str
    away_short: str
    home_crest: str | None = None
    away_crest: str | None = None

    lambda_home: float
    lambda_away: float
    expected_total: float
    ht_expected: float
    sh_expected: float

    home_win: float
    draw: float
    away_win: float
    over_0_5: float
    over_1_5: float
    over_2_5: float
    over_3_5: float
    over_4_5: float
    under_2_5: float
    btts: float
    home_scores: float
    away_scores: float
    home_clean_sheet: float
    away_clean_sheet: float
    ht_over_0_5: float
    gol_nos_dois_tempos: float

    highlight: Destaque | None = None
    deltas: dict[str, float | None] | None = None
    intervals: dict[str, Intervalo] | None = None
    extras: Extras | None = None
    why: list[str] | None = None

    tag: str
    tag_label: str
    confidence: Confianca
    confidence_text: str | None = None

    home_games: int
    away_games: int
    home_games_eff: float
    away_games_eff: float

    home_colocacao: int | None = None
    away_colocacao: int | None = None
    home_forma: list[JogoDaForma] | None = None
    away_forma: list[JogoDaForma] | None = None
    home_sequencia: Sequencia | None = None
    away_sequencia: Sequencia | None = None
    home_saldo_recente: int | None = None
    away_saldo_recente: int | None = None

    desfalques: Desfalques | None = None
    escalacao: Escalacao | None = None


# O que a lista da aba Jogos mostra com o card fechado: o servidor entrega
# so isto em /api/jogos (de 6 MB para ~1,5 MB, antes da compressao), e o
# jogo inteiro em /api/jogos/<id> quando o card abre. Os campos e os tipos
# sao os do Jogo - a lista nunca diverge dele.
CAMPOS_DA_LISTA = (
    "fixture_id", "utc_date", "league", "league_code", "league_curto",
    "league_nome", "home", "away", "home_short", "away_short", "home_crest",
    "away_crest", "expected_total", "home_win", "draw", "away_win",
    "over_2_5", "under_2_5", "btts", "highlight", "tag", "tag_label",
    "confidence", "home_colocacao", "away_colocacao", "home_forma",
    "away_forma", "home_sequencia", "away_sequencia", "home_saldo_recente",
    "away_saldo_recente",
)
# (O pydantic tipa create_model campo a campo; montado de um dict, o
# verificador de tipos nao acha a variante - a de verdade e a com __base__.)
JogoDaLista = create_model(  # type: ignore[call-overload]
    "JogoDaLista", __base__=Modelo,
    **{c: (Jogo.model_fields[c].annotation, Jogo.model_fields[c])
       for c in CAMPOS_DA_LISTA},
)


# ------------------------------------------------------------ resultados.json


class ResumoDaRodada(Modelo):
    jogos: int
    gols: int
    gols_por_jogo: float
    over_2_5: float
    btts: float
    casa_venceu: float
    empates: float


class Previsao(Modelo):
    gols_esperados: float


class JogoEncerrado(Modelo):
    fixture_id: int
    casa: str
    fora: str
    gols_casa: int
    gols_fora: int
    total: int
    previmos: Previsao | None = None


class RodadaEncerrada(Modelo):
    numero: int | None = None
    numero_exato: bool
    de: str
    ate: str
    resumo: ResumoDaRodada
    diferenca_de_gols: float | None = None
    jogos: list[JogoEncerrado]


class Campeonato(Modelo):
    liga: str
    temporada: ResumoDaRodada | None = None
    rodadas: list[RodadaEncerrada]
    ultimo_jogo: str


class Resultados(Modelo):
    campeonatos: list[Campeonato]


# --------------------------------------------------------------- revisao.json


class GolsRevisados(Modelo):
    por_jogo_esperado: float
    por_jogo_saiu: float
    veredito: str


class SurpresaRevisada(Modelo):
    real: float
    esperada: float
    veredito: str


class MercadoRevisado(Modelo):
    mercado: str
    jogos: int
    previsto: float
    aconteceu: float
    veredito: str


class ResumoRevisado(Modelo):
    jogos: int
    gols: GolsRevisados | None = None
    surpresa_1x2: SurpresaRevisada | None = None
    mercados: list[MercadoRevisado]


class JogoRevisado(Modelo):
    fixture_id: int | None = None
    data: str
    casa: str
    fora: str
    gols_casa: int
    gols_fora: int
    gols_esperados: float | None = None
    chance_do_resultado: float | None = None
    rotulo: str | None = None


class RodadaRevisada(Modelo):
    de: str
    ate: str
    resumo: ResumoRevisado
    jogos: list[JogoRevisado]


class LigaRevisada(Modelo):
    liga: str
    ultimo_jogo: str
    competicoes: list[str] | None = None
    acumulado: ResumoRevisado
    rodadas: list[RodadaRevisada]


class Revisao(Modelo):
    ligas: list[LigaRevisada]
    jogos: int


# ------------------------------------------------------------ desempenho.json


class Metrica(Modelo):
    mercado: str
    jogos: int
    brier: float
    log_loss: float
    ganho: float


class FaixaDeCalibracao(Modelo):
    faixa: str
    jogos: int
    previsto: float
    observado: float


class MercadoConferido(Modelo):
    chave: str | None = None
    rotulo: str | None = None
    faixa: str | None = None
    jogos: int
    previsto: float
    aconteceu: float
    veredito: str


class TodosOsMercados(Modelo):
    conferidos: int
    pendentes: int
    faixas: list[MercadoConferido]
    mercados: list[MercadoConferido]


class MedicaoDeCalibracao(Modelo):
    mercado: str
    jogos: int
    previsto: float | None = None
    aconteceu: float | None = None
    inclinacao: float | None = None
    veredito: str


class AjusteDeCalibracao(Modelo):
    quando: str | None = None


class AjusteNovo(Modelo):
    mercados: list[str]


class Recalibracao(Modelo):
    medicao: list[MedicaoDeCalibracao]
    ajuste: AjusteDeCalibracao | None = None
    novo: AjusteNovo | None = None


class LinhaDaRegua(Modelo):
    mercado: str
    jogos: int
    modelo: float
    fechamento: float
    diferenca: float
    lo: float | None = None
    hi: float | None = None


class Regua(Modelo):
    """O modelo contra o preco de fechamento (modelo/regua.py)."""

    jogos: int
    linhas: list[LinhaDaRegua]


class Desempenho(Modelo):
    metricas: list[Metrica] | None = None
    calibracao: list[FaixaDeCalibracao] | None = None
    mercados: TodosOsMercados | None = None
    recalibracao: Recalibracao | None = None
    regua: Regua | None = None


# -------------------------------------------------------------- bilhetes.json


class MomentoAoVivo(Modelo):
    minuto: int
    placar: tuple[int, int]


class ParteDaSelecao(Modelo):
    chave: str
    mercado: str


class Selecao(Modelo):
    fixture_id: int
    chave: str
    jogo: str
    liga: str
    inicio: str
    mercado: str
    prob: float
    situacao: Literal["aguardando", "bateu", "nao_bateu", "anulada"]
    # Varias condicoes do mesmo jogo; `aproximada` quando junta cartao e gol
    # (chance multiplicada, nao conjunta - modelo/bilhetes.chance_conjunta).
    partes: list[ParteDaSelecao] | None = None
    aproximada: bool = False
    # O nome da historia, quando a selecao e um roteiro (Massacre, Jogo pegado...).
    roteiro: str | None = None
    # [casa, fora]: guardados com a selecao, para o bilhete mostrar o escudo
    # mesmo depois que o jogo sai da lista dos proximos.
    escudos: tuple[str | None, str | None] | None = None
    # Montada com o jogo rolando: o minuto e o placar daquele momento.
    ao_vivo: MomentoAoVivo | None = None
    # So nas que falharam (modelo/bilhetes.por_que_falhou).
    motivo_tipo: Literal["azar", "leitura", "indefinido", "sem_xg"] | None = None
    motivo: str | None = None


class Bilhete(Modelo):
    nome: str
    estrategia: str | None = None
    # A historia do bilhete, para o titulo do card (modelo/historias.py).
    titulo: str | None = None
    tipo: Literal["segura", "arriscada", "ao_vivo", "simples"] | None = None
    origem: Literal["manual", "automatico"] = "manual"
    falharam: int = 0
    valor: float
    dia: str
    criado_em: str
    comentario: str | None = None
    selecoes: list[Selecao]
    chance: float | None = None
    situacao: Literal["aguardando", "bateu", "nao_bateu", "anulado"]
    pontos: float | None = None
    # O que o bilhete fez na banca (modelo/bilhetes.aplicar_banca).
    # A aposta do bilhete na banca (a fracao da banca do comeco do dia).
    aposta: float | None = None
    movimento: float | None = None


class DiaDaBanca(Modelo):
    dia: str
    banca: float


class Banca(Modelo):
    atual: float
    inicial: float
    maior: float
    menor: float
    # A aposta de cada bilhete, como fracao da banca do comeco do dia.
    fracao: float
    historico: list[DiaDaBanca]


class FalhasDosBilhetes(Modelo):
    azar: int
    leitura: int
    indefinido: int
    sem_xg: int


class PlacarDosBilhetes(Modelo):
    bilhetes: int
    conferidos: int
    bateram: int
    bateram_esperado: float
    pontos: float
    pontos_esperados: float
    desvio: float


Veredito = Literal["aprendendo", "dentro do esperado", "acima", "abaixo"]


class PlacarDaEstrategia(PlacarDosBilhetes):
    estrategia: str
    veredito: Veredito = "aprendendo"


class FamiliaDeMercado(Modelo):
    familia: str
    mercados: int
    previsto: float
    aconteceu: float
    veredito: Veredito


class FaixaDasSelecoes(Modelo):
    faixa: str
    selecoes: int
    previsto: float
    bateu: float


class ResumoDosBilhetes(Modelo):
    bilhetes: int
    conferidos: int
    bateram: int
    bateram_esperado: float
    pontos: float
    pontos_esperados: float
    desvio: float
    selecoes: int
    selecoes_bateram: int
    selecoes_esperado: float
    falhas: FalhasDosBilhetes | None = None
    faixas: list[FaixaDasSelecoes] = []


class Bilhetes(Modelo):
    banca: Banca | None = None
    familias: list[FamiliaDeMercado] = []
    resumo: ResumoDosBilhetes
    estrategias: list[PlacarDaEstrategia] = []
    bilhetes: list[Bilhete]


# ------------------------------------------------------ /api/ao-vivo (servidor)

Fase = Literal["antes", "1t", "intervalo", "2t", "fim", "adiado"]


class EventoAoVivo(Modelo):
    tipo: str
    texto: str
    minuto: str
    placar: tuple[int, int]
    quando: str
    chances: dict[str, float]


class Lance(Modelo):
    """Um gol ou cartao do jogo, do FotMob (servidor/ao_vivo.py)."""

    tipo: Literal["gol", "gol_contra", "amarelo", "vermelho"]
    lado: Literal["casa", "fora"]
    minuto: str
    jogador: str
    placar: tuple[int, int]


class EstatisticasAoVivo(Modelo):
    """[casa, fora] de cada numero do jogo agora; so os que o FotMob tem."""

    escanteios: tuple[int, int] | None = None
    amarelos: tuple[int, int] | None = None
    vermelhos: tuple[int, int] | None = None
    chutes: tuple[int, int] | None = None
    chutes_no_gol: tuple[int, int] | None = None
    grandes_chances: tuple[int, int] | None = None
    posse: tuple[int, int] | None = None
    xg: tuple[float, float] | None = None
    faltas: tuple[int, int] | None = None
    impedimentos: tuple[int, int] | None = None
    defesas: tuple[int, int] | None = None


class JogoAoVivo(Modelo):
    id: int
    liga: str
    casa: str
    fora: str
    inicio: str
    fase: Fase
    minuto: str
    placar: tuple[int, int]
    placar_1t: tuple[int, int] | None = None
    antes: dict[str, float]
    agora: dict[str, float]
    eventos: list[EventoAoVivo]
    lances: list[Lance] | None = None
    estatisticas: EstatisticasAoVivo | None = None
    escudos: tuple[str | None, str | None] | None = None
    # Os mercados do card, escolhidos jogo a jogo (acompanhamento.mercados_do_card).
    mercados: list[str] = []


class MercadoDoJogo(Modelo):
    chave: str
    rotulo: str
    familia: str
    prob: float
    bateu: bool | None = None


class ChancesDoJogo(Modelo):
    casa: float | None = None
    empate: float | None = None
    fora: float | None = None


class JogoDetalhado(Modelo):
    """/api/jogo/<id> (servidor/jogo.py): um jogo inteiro, do banco."""

    fixture_id: int
    liga: str | None = None
    data: str
    casa: str | None = None
    fora: str | None = None
    placar: tuple[int, int] | None = None
    gols_esperados: tuple[float | None, float | None]
    chances: ChancesDoJogo
    versao: str | None = None
    arbitro: str | None = None
    escudos: tuple[str | None, str | None] | None = None
    mercados: list[MercadoDoJogo]
    # As chaves dos mercados mais provaveis, na ordem do modal.
    destaques: list[str] = []
    desfalques: Desfalques | None = None
    escalacao_prevista: Escalacao | None = None
    lances: list[Lance] | None = None
    estatisticas: EstatisticasAoVivo | None = None
    escalacao: Escalacao | None = None


class AoVivo(Modelo):
    atualizado_em: str | None = None
    proxima_leitura: str | None = None
    encerrado: bool | None = None
    jogos: list[JogoAoVivo]
    erro: str | None = None


# O que cada arquivo de dados/ tem: e o que o pipeline confere antes de gravar.
ARQUIVOS = {
    "meta": Meta,
    "jogos": list[Jogo],
    "resultados": Resultados,
    "revisao": Revisao,
    "desempenho": Desempenho,
    "bilhetes": Bilhetes,
}

# Os tipos que a tela recebe (os de cima e o do ao vivo): e o que vira
# TypeScript.
PARA_A_TELA = [
    Meta, Jogo, JogoDaLista, Resultados, Revisao, Desempenho, AoVivo, JogoDetalhado,
    Bilhetes,
]
