// Os tipos que a tela usa. Nao sao escritos aqui: saem do contrato dos
// dados (saida/contrato.py, no Python), gerados em contrato.ts. Mudou o
// formato de um arquivo? Mude la, rode ferramentas/contrato.py e, aqui,
// `npm run contrato` - e o build acusa onde a tela precisa acompanhar.

export type {
  AoVivo, Arbitro, Campeonato, Desempenho, Destaque, Destaques, EventoAoVivo,
  Extra, FaixaDeAcerto, GolsRevisados, Intervalo, ItemDestaque, Jogo,
  JogoAoVivo, JogoDaForma, JogoEncerrado, JogoRevisado, LigaRevisada,
  MercadoConferido, MercadoRevisado, Meta, Metrica, Resultados,
  ResumoDaRodada, ResumoRevisado, Revisao, RodadaEncerrada, Sequencia,
  SurpresaRevisada, Lance, EstatisticasAoVivo, Desfalque, Desfalques,
  Escalacao, TimeEscalado, JogoDetalhado, MercadoDoJogo,
  Bilhete, Bilhetes, Selecao, ResumoDosBilhetes, PlacarDaEstrategia, FamiliaDeMercado,
} from "./contrato";

import type { Jogo, JogoAoVivo } from "./contrato";

export type Confianca = Jogo["confidence"];
export type Fase = JogoAoVivo["fase"];
export type Veredito = string;
