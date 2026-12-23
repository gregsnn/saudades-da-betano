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
  * `contrato.py --conferir` diz se os dois estao em dia.

Os nomes das classes sao os nomes dos tipos na tela. Campo novo que a tela
nao usa pode existir no JSON sem estar aqui (extra="ignore"); campo que a
tela usa precisa estar.
"""

from saida.contrato.ao_vivo import (  # noqa: F401
    AoVivo,
    Avaliacao,
    ChancesDoJogo,
    EstadoDoBilhete,
    EstatisticasAoVivo,
    EventoAoVivo,
    Fase,
    JogoAoVivo,
    JogoDetalhado,
    Lance,
    MercadoDoJogo,
    Passo,
)
from saida.contrato.arquivos import (  # noqa: F401
    ARQUIVOS,
    PARA_A_TELA,
)
from saida.contrato.base import (  # noqa: F401
    Confianca,
    Modelo,
)
from saida.contrato.bilhetes import (  # noqa: F401
    Banca,
    Bilhete,
    BilheteGuardado,
    Bilhetes,
    CotacaoDaCasa,
    DiaDaBanca,
    FaixaDasSelecoes,
    FalhasDosBilhetes,
    FamiliaDeMercado,
    MomentoAoVivo,
    PalpitesDoJogo,
    ParteDaSelecao,
    PedidoDeBilhete,
    PlacarDaEstrategia,
    PlacarDosBilhetes,
    PreviaDoBilhete,
    ResumoDosBilhetes,
    Selecao,
    Veredito,
)
from saida.contrato.desempenho import (  # noqa: F401
    AjusteDeCalibracao,
    AjusteNovo,
    Desempenho,
    FaixaDeCalibracao,
    LinhaDaRegua,
    MedicaoDeCalibracao,
    MercadoConferido,
    Metrica,
    Recalibracao,
    Regua,
    TodosOsMercados,
)
from saida.contrato.jogos import (  # noqa: F401
    CAMPOS_DA_LISTA,
    Desfalque,
    Desfalques,
    Destaque,
    Escalacao,
    Intervalo,
    Jogo,
    JogoDaForma,
    JogoDaLista,
    Sequencia,
    TimeEscalado,
)
from saida.contrato.meta import (  # noqa: F401
    CampeonatoDoMenu,
    CampeonatosDoMenu,
    Meta,
)
from saida.contrato.resultados import (  # noqa: F401
    Campeonato,
    JogoEncerrado,
    Previsao,
    Resultados,
    ResumoDaRodada,
    RodadaEncerrada,
)
from saida.contrato.revisao import (  # noqa: F401
    GolsRevisados,
    JogoRevisado,
    LigaRevisada,
    MercadoRevisado,
    ResumoRevisado,
    Revisao,
    RodadaRevisada,
    SurpresaRevisada,
)
