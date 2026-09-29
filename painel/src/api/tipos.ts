// Os tipos que a tela usa. Nao sao escritos aqui: saem do contrato dos
// dados (saida/contrato.py, no Python), gerados em contrato.ts. Mudou o
// formato de um arquivo? Mude la, rode ferramentas/contrato.py e, aqui,
// `npm run contrato` - e o build acusa onde a tela precisa acompanhar.

export type {
  AoVivo,
  Arbitro,
  Avaliacao,
  Bilhete,
  Bilhetes,
  Campeonato,
  Desempenho,
  Desfalque,
  Desfalques,
  Destaque,
  Escalacao,
  EstadoDoBilhete,
  EstatisticasAoVivo,
  EventoAoVivo,
  Extra,
  FamiliaDeMercado,
  GolsRevisados,
  Intervalo,
  Jogo,
  JogoAoVivo,
  JogoDaForma,
  JogoDaLista,
  JogoDetalhado,
  JogoEncerrado,
  JogoRevisado,
  Lance,
  LigaRevisada,
  MercadoConferido,
  MercadoDoJogo,
  MercadoRevisado,
  Meta,
  Metrica,
  Passo,
  PlacarDaEstrategia,
  Resultados,
  ResumoDaRodada,
  ResumoDosBilhetes,
  ResumoRevisado,
  Revisao,
  RodadaEncerrada,
  Selecao,
  Sequencia,
  SurpresaRevisada,
  TimeEscalado,
} from "./contrato";

import type { Jogo, JogoAoVivo } from "./contrato";

export type Confianca = Jogo["confidence"];
export type Fase = JogoAoVivo["fase"];
export type Veredito = string;
