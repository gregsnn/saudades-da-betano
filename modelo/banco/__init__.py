"""
O banco: guardar o que foi previsto e conferir contra o que aconteceu.

E a peca que separa este projeto de uma planilha com formulas. Sem ela da
para afirmar que o modelo acerta; com ela da para medir.

As tabelas principais, com a mesma regra em comum:

    previsoes   uma linha por jogo previsto
    mercados    uma linha por mercado de cada previsao

**Previsao ja conferida nunca e reescrita.** E a regra mais importante daqui,
e esta no `WHERE ... IS NULL` de cada UPDATE. Sem ela, uma execucao feita
depois do jogo reescreveria a previsao com a base que ja viu o resultado, e
a medicao de acerto viraria autoelogio silencioso.

Cada linha guarda tambem a versao do modelo que a gerou, para que a
comparacao entre versoes continue possivel depois de uma mudanca.

Cada tabela no seu arquivo: previsoes.py, mercados.py, jogos.py (o antes e
o depois de cada jogo), bilhetes_do_dia.py; a estrutura e o abrir em
conexao.py. E a unica porta do SQLite no projeto (desde 28/09/2026 - antes
os bilhetes, os resultados recentes e o modal da tela abriam o banco por
conta propria). A excecao de proposito: ferramentas/ja_tem_ao_vivo.py, que
roda no GitHub antes de instalar qualquer biblioteca e so pode usar Python
puro.

Tudo aqui recebe o caminho do banco como parametro, em vez de ler das
opcoes: e o que deixa os testes rodarem cada um no seu arquivo temporario.
"""

from modelo.banco.bilhetes_do_dia import (  # noqa: F401
    ESTRUTURA_DOS_BILHETES,
    bilhetes_gravados,
    gravar_bilhetes,
)
from modelo.banco.conexao import (  # noqa: F401
    ESTRUTURA_DAS_PREVISOES,
    ESTRUTURA_DO_ANTES_DO_JOGO,
    ESTRUTURA_DO_DEPOIS_DO_JOGO,
    ESTRUTURA_DOS_MERCADOS,
    _abrir,
    enxugar_arquivo,
)
from modelo.banco.jogos import (  # noqa: F401
    conferir_extras,
    contagens_do_fotmob,
    encerrados_sem_detalhe,
    escudos_dos_jogos,
    guardar_antes_do_jogo,
    guardar_depois_do_jogo,
    jogo_guardado,
    jogos_com_extra_pendente,
    placar_e_xg,
)
from modelo.banco.mercados import (  # noqa: F401
    DIAS_DE_MERCADO_VIVO,
    FAIXAS_DE_CHANCE,
    acerto_dos_mercados,
    bateu_de_cada,
    compactar_mercados,
    conferidos_e_familias_antigas,
    conferir_mercados,
    fixtures_com_mercados_pendentes,
    guardar_mercados,
)
from modelo.banco.previsoes import (  # noqa: F401
    EPS,
    JOGOS_MINIMOS_PARA_MEDIA,
    MERCADOS_AVALIADOS,
    PREVISOES_MINIMAS_PARA_MEDIA,
    acerto_do_modelo,
    calibracao_medida,
    conferir_previsoes,
    dias_com_jogo_a_conferir,
    exportar_csv,
    guardar_previsoes,
    media_de_gols_da_liga,
    previsoes_conferidas,
    previsoes_dos_jogos,
    previsoes_entre,
    previsto_antes,
    taxas_de_referencia,
)
