"""
bilhetes.json: os bilhetes conferidos, a banca e o placar por selo.
"""

from typing import Annotated, Literal

from pydantic import Field

from saida.contrato.ao_vivo import EstadoDoBilhete, Passo
from saida.contrato.base import Modelo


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
    # O placar do jogo, depois de encerrado (a conferencia do pipeline).
    placar_final: tuple[int, int] | None = None
    # Nas que falharam (modelo/bilhetes.por_que_falhou) e nas anuladas por
    # jogo cancelado ou adiado (so o texto).
    motivo_tipo: Literal["azar", "leitura", "indefinido", "sem_xg"] | None = None
    motivo: str | None = None
    # A chance pela media das casas no apito (modelo/bilhetes/odd_final.py).
    odd_final: float | None = None
    # Cada condicao como passo de bilhete, com {casa} e {fora} no lugar dos
    # nomes (modelo/passos.py).
    passos: list[Passo]


Forma = Literal["simples", "múltipla", "ao vivo"]
Nivel = Literal["barbada", "equilibrada", "zebra", "bingo"]


Sentido = Literal["a favor", "contra", "igual"]


class OddFinalDoBilhete(Modelo):
    """O prometido contra a odd final; o palpite sem odd segue com o prometido."""

    prometida: float
    chance: float
    com_odd: int
    total: int
    sentido: Sentido


class Bilhete(Modelo):
    # Estavel (dia, hora e nome): o servidor manda o estado de agora por ele.
    id: str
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
    odd_final: OddFinalDoBilhete | None = None
    # O selo (modelo/bilhetes/niveis.py) e em que pe estava quando o pipeline
    # rodou (o servidor atualiza os que aguardam, em /api/ao-vivo).
    forma: Forma
    nivel: Nivel
    estado: EstadoDoBilhete


class CotacaoDaCasa(Modelo):
    """O que a casa paga contra a chance do bilhete (modelo/bilhetes/cotacao.py)."""

    # Falso com jogo rolando ou bilhete decidido: so o aviso.
    comparavel: bool
    # Toda selecao tem a media das odds das casas para conferir.
    conferido: bool = False
    chance: float | None = None
    # A menor cotacao que devolve o apostado.
    minima: float | None = None
    aviso: str | None = None
    casas: int | None = None
    visto_em: str | None = None
    # So com a cotacao digitada: quanto volta, em media, a cada 100.
    cotacao: float | None = None
    retorno: float | None = None
    veredito: Literal["bem", "mal", "justo"] | None = None
    frase: str | None = None


class OpcaoDePalpite(Modelo):
    chave: str
    rotulo: str
    chance: float


class GrupoDePalpites(Modelo):
    titulo: str
    opcoes: list[OpcaoDePalpite]


class PalpitesDoJogo(Modelo):
    """O que da para escolher num jogo (modelo/bilhetes/a_mao.py)."""

    grupos: list[GrupoDePalpites]


class PalpiteEscolhido(Modelo):
    fixture_id: Annotated[int, Field(ge=0, le=2**63 - 1)]
    chave: Annotated[str, Field(max_length=40)]


class PedidoDeBilhete(Modelo):
    """O que a tela manda para montar um bilhete."""

    nome: Annotated[str, Field(max_length=60)] = ""
    palpites: Annotated[list[PalpiteEscolhido], Field(max_length=40)]


class PreviaDoBilhete(Modelo):
    """O bilhete antes de guardar: a chance de tudo bater e quanto deveria pagar."""

    dia: str
    chance: float
    cotacao: float
    # "Faltam 2 jogos: ..."; so sem isto da para guardar.
    falta: str | None


class BilheteGuardado(Modelo):
    id: str
    dia: str


class DiaDaBanca(Modelo):
    dia: str
    banca: float


class Banca(Modelo):
    # O que sobra, com as apostas dos bilhetes em jogo ja tiradas.
    atual: float
    # Quanto esta apostado nos bilhetes que ainda nao decidiram.
    em_jogo: float = 0.0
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
    # Em dinheiro da banca: o apostado nos decididos, o que voltou dos que
    # bateram e o desvio do que devia voltar.
    apostado: float = 0.0
    voltou: float = 0.0
    desvio_apostado: float = 0.0


Veredito = Literal["aprendendo", "dentro do esperado", "acima", "abaixo"]


class PlacarDaEstrategia(PlacarDosBilhetes):
    estrategia: str
    veredito: Veredito = "aprendendo"


class FaseDosBilhetes(PlacarDosBilhetes):
    """Os bilhetes de antes ou de depois da ultima mudanca do calculo."""

    titulo: str
    veredito: Veredito = "aprendendo"
    estrategias: list[PlacarDaEstrategia]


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


class ContraAOddFinal(Modelo):
    """Para que lado a odd andou depois dos bilhetes, em media."""

    palpites: int
    jogos: int
    # Quantos jogos o veredito espera.
    minimo: int
    a_favor: int
    contra: int
    media: float | None
    veredito: Literal["aprendendo", "sem sinal", "a favor", "contra"]


class ResumoDosBilhetes(Modelo):
    bilhetes: int
    conferidos: int
    bateram: int
    bateram_esperado: float
    pontos: float
    pontos_esperados: float
    desvio: float
    # Em dinheiro da banca: o apostado nos decididos, o que voltou dos que
    # bateram e o desvio do que devia voltar.
    apostado: float = 0.0
    voltou: float = 0.0
    desvio_apostado: float = 0.0
    selecoes: int
    selecoes_bateram: int
    selecoes_esperado: float
    falhas: FalhasDosBilhetes | None = None
    faixas: list[FaixaDasSelecoes] = []


class Bilhetes(Modelo):
    banca: Banca | None = None
    familias: list[FamiliaDeMercado] = []
    odd_final: ContraAOddFinal | None = None
    resumo: ResumoDosBilhetes
    fases: list[FaseDosBilhetes] = []
    estrategias: list[PlacarDaEstrategia] = []
    bilhetes: list[Bilhete]
