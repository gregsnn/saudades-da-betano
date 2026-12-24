/* Gerado de saida/contrato.py (ferramentas/contrato.py + npm run contrato). Nao edite. */

/**
 * Gerado por ferramentas/contrato.py a partir de saida/contrato.py. Nao edite.
 */
export interface Contrato {
  AoVivo: AoVivo;
  BilheteGuardado: BilheteGuardado;
  Bilhetes: Bilhetes;
  CotacaoDaCasa: CotacaoDaCasa;
  Desempenho: Desempenho;
  Jogo: Jogo;
  JogoDaLista: JogoDaLista;
  JogoDetalhado: JogoDetalhado;
  Meta: Meta;
  PalpitesDoJogo: PalpitesDoJogo;
  PedidoDeBilhete: PedidoDeBilhete;
  PreviaDoBilhete: PreviaDoBilhete;
  Resultados: Resultados;
  Revisao: Revisao;
}
export interface AoVivo {
  atualizado_em?: string | null;
  bilhetes: {
    [k: string]: EstadoDoBilhete;
  };
  encerrado?: boolean | null;
  erro?: string | null;
  jogos: JogoAoVivo[];
  proxima_leitura?: string | null;
}
/**
 * Em que pe o bilhete esta (modelo/bilhetes/agora.py).
 */
export interface EstadoDoBilhete {
  colocado: number;
  decidido_em?: string | null;
  fase: "decidido" | "rolando" | "esperando";
  provisorio?: ("bateu" | "caiu" | "anulado") | null;
  resultado: "bateu" | "caiu" | "anulado" | "rolando" | "esperando";
  voltou: number;
}
export interface JogoAoVivo {
  agora: {
    [k: string]: number;
  };
  antes: {
    [k: string]: number;
  };
  casa: string;
  conferencia: {
    [k: string]: Avaliacao;
  };
  contagens: {
    /**
     * @minItems 2
     * @maxItems 2
     */
    [k: string]: [number, number];
  };
  escudos?: [string | null, string | null] | null;
  estatisticas?: EstatisticasAoVivo | null;
  eventos: EventoAoVivo[];
  fase: "antes" | "1t" | "intervalo" | "2t" | "fim" | "adiado";
  fora: string;
  id: number;
  inicio: string;
  lances?: Lance[] | null;
  liga: string;
  mercados?: string[];
  minuto: string;
  passos: {
    [k: string]: Passo;
  };
  /**
   * @minItems 2
   * @maxItems 2
   */
  placar: [number, number];
  placar_1t?: [number, number] | null;
  rolando: boolean;
}
/**
 * Um mercado com o jogo como esta (modelo/conferencia_ao_vivo.py): bateu e
 * caiu sao definitivos; batendo e faltando mudam com o jogo.
 */
export interface Avaliacao {
  estado: "bateu" | "caiu" | "batendo" | "faltando";
  texto: string;
}
/**
 * [casa, fora] de cada numero do jogo agora; so os que a BSD tem.
 */
export interface EstatisticasAoVivo {
  amarelos?: [number, number] | null;
  chutes?: [number, number] | null;
  chutes_no_gol?: [number, number] | null;
  defesas?: [number, number] | null;
  escanteios?: [number, number] | null;
  faltas?: [number, number] | null;
  grandes_chances?: [number, number] | null;
  impedimentos?: [number, number] | null;
  posse?: [number, number] | null;
  vermelhos?: [number, number] | null;
  xg?: [number, number] | null;
}
export interface EventoAoVivo {
  chances: {
    [k: string]: number;
  };
  minuto: string;
  /**
   * @minItems 2
   * @maxItems 2
   */
  placar: [number, number];
  quando: string;
  texto: string;
  tipo: string;
}
/**
 * Um gol ou cartao do jogo, da BSD (servidor/ao_vivo.py).
 */
export interface Lance {
  jogador: string;
  lado: "casa" | "fora";
  minuto: string;
  /**
   * @minItems 2
   * @maxItems 2
   */
  placar: [number, number];
  tipo: "gol" | "gol_contra" | "amarelo" | "vermelho";
}
/**
 * Um mercado como passo de bilhete (modelo/passos.py): a linha em destaque
 * ("Menos de 4.5") e o mercado embaixo ("Total de gols"). Nos de numero, o
 * que a contagem ao vivo precisa: a familia, de quem, o alvo (o numero que
 * decide), o sentido e a palavra da conta ("5 de 6 escanteios").
 */
export interface Passo {
  alvo?: number | null;
  chave: string;
  conta?: string | null;
  familia?: string | null;
  linha: string;
  mais?: boolean | null;
  mercado: string;
  quem?: ("total" | "casa" | "fora") | null;
}
export interface BilheteGuardado {
  dia: string;
  id: string;
}
export interface Bilhetes {
  banca?: Banca | null;
  bilhetes: Bilhete[];
  estrategias?: PlacarDaEstrategia[];
  familias?: FamiliaDeMercado[];
  fases?: FaseDosBilhetes[];
  odd_final?: ContraAOddFinal | null;
  resumo: ResumoDosBilhetes;
}
export interface Banca {
  atual: number;
  em_jogo?: number;
  fracao: number;
  historico: DiaDaBanca[];
  inicial: number;
  maior: number;
  menor: number;
}
export interface DiaDaBanca {
  banca: number;
  dia: string;
}
export interface Bilhete {
  aposta?: number | null;
  chance?: number | null;
  comentario?: string | null;
  criado_em: string;
  dia: string;
  estado: EstadoDoBilhete;
  estrategia?: string | null;
  falharam?: number;
  forma: "simples" | "múltipla" | "ao vivo";
  id: string;
  movimento?: number | null;
  nivel: "barbada" | "equilibrada" | "zebra" | "bingo";
  nome: string;
  odd_final?: OddFinalDoBilhete | null;
  origem?: "manual" | "automatico";
  pontos?: number | null;
  selecoes: Selecao[];
  situacao: "aguardando" | "bateu" | "nao_bateu" | "anulado";
  tipo?: ("segura" | "arriscada" | "ao_vivo" | "simples") | null;
  titulo?: string | null;
  valor: number;
}
/**
 * O prometido contra a odd final; o palpite sem odd segue com o prometido.
 */
export interface OddFinalDoBilhete {
  chance: number;
  com_odd: number;
  prometida: number;
  sentido: "a favor" | "contra" | "igual";
  total: number;
}
export interface Selecao {
  ao_vivo?: MomentoAoVivo | null;
  aproximada?: boolean;
  chave: string;
  escudos?: [string | null, string | null] | null;
  fixture_id: number;
  inicio: string;
  jogo: string;
  liga: string;
  mercado: string;
  motivo?: string | null;
  motivo_tipo?: ("azar" | "leitura" | "indefinido" | "sem_xg") | null;
  odd_final?: number | null;
  partes?: ParteDaSelecao[] | null;
  passos: Passo[];
  placar_final?: [number, number] | null;
  prob: number;
  roteiro?: string | null;
  situacao: "aguardando" | "bateu" | "nao_bateu" | "anulada";
}
export interface MomentoAoVivo {
  minuto: number;
  /**
   * @minItems 2
   * @maxItems 2
   */
  placar: [number, number];
}
export interface ParteDaSelecao {
  chave: string;
  mercado: string;
}
export interface PlacarDaEstrategia {
  apostado?: number;
  bateram: number;
  bateram_esperado: number;
  bilhetes: number;
  conferidos: number;
  desvio: number;
  desvio_apostado?: number;
  estrategia: string;
  pontos: number;
  pontos_esperados: number;
  veredito?: "aprendendo" | "dentro do esperado" | "acima" | "abaixo";
  voltou?: number;
}
export interface FamiliaDeMercado {
  aconteceu: number;
  familia: string;
  mercados: number;
  previsto: number;
  veredito: "aprendendo" | "dentro do esperado" | "acima" | "abaixo";
}
/**
 * Os bilhetes de antes ou de depois da ultima mudanca do calculo.
 */
export interface FaseDosBilhetes {
  apostado?: number;
  bateram: number;
  bateram_esperado: number;
  bilhetes: number;
  conferidos: number;
  desvio: number;
  desvio_apostado?: number;
  estrategias: PlacarDaEstrategia[];
  pontos: number;
  pontos_esperados: number;
  titulo: string;
  veredito?: "aprendendo" | "dentro do esperado" | "acima" | "abaixo";
  voltou?: number;
}
/**
 * Para que lado a odd andou depois dos bilhetes, em media.
 */
export interface ContraAOddFinal {
  a_favor: number;
  contra: number;
  jogos: number;
  media: number | null;
  minimo: number;
  palpites: number;
  veredito: "aprendendo" | "sem sinal" | "a favor" | "contra";
}
export interface ResumoDosBilhetes {
  apostado?: number;
  bateram: number;
  bateram_esperado: number;
  bilhetes: number;
  conferidos: number;
  desvio: number;
  desvio_apostado?: number;
  faixas?: FaixaDasSelecoes[];
  falhas?: FalhasDosBilhetes | null;
  pontos: number;
  pontos_esperados: number;
  selecoes: number;
  selecoes_bateram: number;
  selecoes_esperado: number;
  voltou?: number;
}
export interface FaixaDasSelecoes {
  bateu: number;
  faixa: string;
  previsto: number;
  selecoes: number;
}
export interface FalhasDosBilhetes {
  azar: number;
  indefinido: number;
  leitura: number;
  sem_xg: number;
}
/**
 * O que a casa paga contra a chance do bilhete (modelo/bilhetes/cotacao.py).
 */
export interface CotacaoDaCasa {
  aviso?: string | null;
  casas?: number | null;
  chance?: number | null;
  comparavel: boolean;
  conferido?: boolean;
  cotacao?: number | null;
  frase?: string | null;
  minima?: number | null;
  retorno?: number | null;
  veredito?: ("bem" | "mal" | "justo") | null;
  visto_em?: string | null;
}
export interface Desempenho {
  calibracao?: FaixaDeCalibracao[] | null;
  mercados?: TodosOsMercados | null;
  metricas?: Metrica[] | null;
  metricas_por_origem?: MetricasPorOrigem | null;
  recalibracao?: Recalibracao | null;
  regua?: Regua | null;
}
export interface FaixaDeCalibracao {
  faixa: string;
  jogos: number;
  observado: number;
  previsto: number;
}
export interface TodosOsMercados {
  conferidos: number;
  faixas: MercadoConferido[];
  mercados: MercadoConferido[];
  pendentes: number;
}
export interface MercadoConferido {
  aconteceu: number;
  chave?: string | null;
  faixa?: string | null;
  jogos: number;
  previsto: number;
  rotulo?: string | null;
  veredito: string;
}
export interface Metrica {
  brier: number;
  ganho: number;
  jogos: number;
  log_loss: number;
  mercado: string;
}
/**
 * As previsoes da media das odds e as do calculo do app, separadas.
 */
export interface MetricasPorOrigem {
  app: Metrica[];
  odds: Metrica[];
}
export interface Recalibracao {
  ajuste?: AjusteDeCalibracao | null;
  medicao: MedicaoDeCalibracao[];
  novo?: AjusteNovo | null;
}
export interface AjusteDeCalibracao {
  quando?: string | null;
}
export interface MedicaoDeCalibracao {
  aconteceu?: number | null;
  inclinacao?: number | null;
  jogos: number;
  mercado: string;
  previsto?: number | null;
  veredito: string;
}
export interface AjusteNovo {
  mercados: string[];
}
/**
 * O modelo contra o preco de fechamento (modelo/regua.py).
 */
export interface Regua {
  jogos: number;
  linhas: LinhaDaRegua[];
}
export interface LinhaDaRegua {
  diferenca: number;
  fechamento: number;
  hi?: number | null;
  jogos: number;
  lo?: number | null;
  mercado: string;
  modelo: number;
}
export interface Jogo {
  away: string;
  away_colocacao?: number | null;
  away_crest?: string | null;
  away_forma?: JogoDaForma[] | null;
  away_games: number;
  away_games_eff: number;
  away_saldo_recente?: number | null;
  away_sequencia?: Sequencia | null;
  away_short: string;
  away_win: number;
  confidence: "alta" | "media" | "baixa";
  confidence_text?: string | null;
  deltas?: {
    [k: string]: number | null;
  } | null;
  desfalques?: Desfalques | null;
  draw: number;
  escalacao?: Escalacao | null;
  expected_total: number;
  fixture_id: number;
  gols_normais?: number | null;
  highlight?: Destaque | null;
  home: string;
  home_colocacao?: number | null;
  home_crest?: string | null;
  home_forma?: JogoDaForma[] | null;
  home_games: number;
  home_games_eff: number;
  home_saldo_recente?: number | null;
  home_sequencia?: Sequencia | null;
  home_short: string;
  home_win: number;
  ht_away_win: number;
  ht_draw: number;
  ht_expected: number;
  ht_home_win: number;
  ht_over_0_5: number;
  ht_over_1_5: number;
  intervals?: {
    [k: string]: Intervalo;
  } | null;
  lambda_away: number;
  lambda_home: number;
  league: string;
  league_code: string;
  league_curto: string;
  league_nome: string;
  mercado?: Mercado | null;
  over_0_5: number;
  over_1_5: number;
  over_2_5: number;
  over_3_5: number;
  over_4_5: number;
  sh_expected: number;
  tag: string;
  tag_label: string;
  under_2_5: number;
  utc_date: string;
  why?: string[] | null;
}
export interface JogoDaForma {
  adversario: string;
  colocacao_adversario?: number | null;
  data: string;
  gols_adversario: number;
  gols_time: number;
  mando: "casa" | "fora";
  resultado: "V" | "E" | "D";
}
export interface Sequencia {
  contagem: number;
  tipo: string;
}
export interface Desfalques {
  casa: Desfalque[];
  fora: Desfalque[];
}
export interface Desfalque {
  jogador: string;
  motivo: "lesao" | "suspensao" | "outro";
  volta?: string | null;
}
/**
 * A da BSD: provavel (prevista), ultima (a do jogo anterior) ou confirmada.
 */
export interface Escalacao {
  casa: TimeEscalado;
  fora: TimeEscalado;
  tipo: "provavel" | "ultima" | "confirmada";
}
export interface TimeEscalado {
  formacao?: string | null;
  titulares: string[];
}
export interface Destaque {
  base?: number | null;
  chave: string;
  delta?: number | null;
  market: string;
  prob: number;
}
export interface Intervalo {
  hi: number;
  largura: number;
  lo: number;
}
/**
 * A media das odds das casas, sem a margem, e os placares que saem dela.
 */
export interface Mercado {
  away_win: number;
  casas: number;
  draw: number;
  gols_casa: number;
  gols_fora: number;
  home_win: number;
  over_1_5?: number | null;
  over_2_5: number;
  over_3_5?: number | null;
  placares: PlacarProvavel[];
  placares_do_modelo: PlacarProvavel[];
  visto_em: string;
}
export interface PlacarProvavel {
  casa: number;
  fora: number;
  p: number;
}
export interface JogoDaLista {
  away: string;
  away_colocacao?: number | null;
  away_crest?: string | null;
  away_forma?: JogoDaForma[] | null;
  away_saldo_recente?: number | null;
  away_sequencia?: Sequencia | null;
  away_short: string;
  away_win: number;
  confidence: "alta" | "media" | "baixa";
  draw: number;
  expected_total: number;
  fixture_id: number;
  gols_normais?: number | null;
  highlight?: Destaque | null;
  home: string;
  home_colocacao?: number | null;
  home_crest?: string | null;
  home_forma?: JogoDaForma[] | null;
  home_saldo_recente?: number | null;
  home_sequencia?: Sequencia | null;
  home_short: string;
  home_win: number;
  league: string;
  league_code: string;
  league_curto: string;
  league_nome: string;
  over_2_5: number;
  tag: string;
  tag_label: string;
  under_2_5: number;
  utc_date: string;
}
/**
 * /api/jogo/<id> (servidor/jogo.py): um jogo inteiro, do banco.
 */
export interface JogoDetalhado {
  arbitro?: string | null;
  casa?: string | null;
  chances: ChancesDoJogo;
  data: string;
  desfalques?: Desfalques | null;
  destaques?: string[];
  escalacao?: Escalacao | null;
  escalacao_prevista?: Escalacao | null;
  escudos?: [string | null, string | null] | null;
  estatisticas?: EstatisticasAoVivo | null;
  fixture_id: number;
  fora?: string | null;
  /**
   * @minItems 2
   * @maxItems 2
   */
  gols_esperados: [number | null, number | null];
  lances?: Lance[] | null;
  liga?: string | null;
  mercados: MercadoDoJogo[];
  placar?: [number, number] | null;
  versao?: string | null;
}
export interface ChancesDoJogo {
  casa?: number | null;
  empate?: number | null;
  fora?: number | null;
}
export interface MercadoDoJogo {
  bateu?: boolean | null;
  chave: string;
  familia: string;
  passo: Passo;
  prob: number;
  rotulo: string;
}
export interface Meta {
  atualizado_em: string;
  campeonatos?: CampeonatosDoMenu | null;
  formato: number;
  ignorados: number;
  jogos: number;
  ligas: number;
}
export interface CampeonatosDoMenu {
  jogos: CampeonatoDoMenu[];
  resultados: CampeonatoDoMenu[];
  revisao: CampeonatoDoMenu[];
}
export interface CampeonatoDoMenu {
  curto?: string | null;
  liga: string;
  n: number;
}
/**
 * O que da para escolher num jogo (modelo/bilhetes/a_mao.py).
 */
export interface PalpitesDoJogo {
  grupos: GrupoDePalpites[];
}
export interface GrupoDePalpites {
  opcoes: OpcaoDePalpite[];
  titulo: string;
}
export interface OpcaoDePalpite {
  chance: number;
  chave: string;
  rotulo: string;
}
/**
 * O que a tela manda para montar um bilhete.
 */
export interface PedidoDeBilhete {
  nome?: string;
  /**
   * @maxItems 40
   */
  palpites: PalpiteEscolhido[];
}
export interface PalpiteEscolhido {
  chave: string;
  fixture_id: number;
}
/**
 * O bilhete antes de guardar: a chance de tudo bater e quanto deveria pagar.
 */
export interface PreviaDoBilhete {
  chance: number;
  cotacao: number;
  dia: string;
  falta: string | null;
}
export interface Resultados {
  campeonatos: Campeonato[];
}
export interface Campeonato {
  liga: string;
  rodadas: RodadaEncerrada[];
  temporada?: ResumoDaRodada | null;
  ultimo_jogo: string;
}
export interface RodadaEncerrada {
  ate: string;
  de: string;
  diferenca_de_gols?: number | null;
  fase?: string | null;
  jogos: JogoEncerrado[];
  numero?: number | null;
  numero_exato: boolean;
  resumo: ResumoDaRodada;
}
export interface JogoEncerrado {
  casa: string;
  fixture_id: number;
  fora: string;
  gols_casa: number;
  gols_fora: number;
  previmos?: Previsao | null;
  total: number;
}
export interface Previsao {
  gols_esperados: number;
}
export interface ResumoDaRodada {
  casa_venceu: number;
  empates: number;
  gols: number;
  gols_por_jogo: number;
  jogos: number;
  over_2_5: number;
}
export interface Revisao {
  jogos: number;
  ligas: LigaRevisada[];
}
export interface LigaRevisada {
  acumulado: ResumoRevisado;
  competicoes?: string[] | null;
  liga: string;
  rodadas: RodadaRevisada[];
  ultimo_jogo: string;
}
export interface ResumoRevisado {
  gols?: GolsRevisados | null;
  jogos: number;
  mercados: MercadoRevisado[];
  surpresa_1x2?: SurpresaRevisada | null;
}
export interface GolsRevisados {
  por_jogo_esperado: number;
  por_jogo_saiu: number;
  veredito: string;
}
export interface MercadoRevisado {
  aconteceu: number;
  jogos: number;
  mercado: string;
  previsto: number;
  veredito: string;
}
export interface SurpresaRevisada {
  esperada: number;
  real: number;
  veredito: string;
}
export interface RodadaRevisada {
  ate: string;
  de: string;
  jogos: JogoRevisado[];
  resumo: ResumoRevisado;
}
export interface JogoRevisado {
  casa: string;
  chance_do_resultado?: number | null;
  data: string;
  fixture_id?: number | null;
  fora: string;
  gols_casa: number;
  gols_esperados?: number | null;
  gols_fora: number;
  rotulo?: string | null;
}
