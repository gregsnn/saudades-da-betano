// O formato de cada arquivo que o pipeline grava em dados/ (saida/dados_json.py)
// e que o servidor entrega em /api/<aba>. Se o Python mudar um campo, e aqui
// que o build acusa - antes de a tela quebrar no celular.

export type Confianca = "alta" | "media" | "baixa";
export type Chance = number; // 0 a 1

// ---------------------------------------------------------------- meta.json

export interface Meta {
  formato: number;
  atualizado_em: string;
  jogos: number;
  ligas: number;
  ignorados: number;
}

// --------------------------------------------------------------- jogos.json

export interface Destaque {
  market: string;
  chave: string;
  prob: Chance;
  delta: number | null;
  base: Chance | null;
}

export interface Intervalo {
  lo: Chance;
  hi: Chance;
  largura: number;
}

export interface JogoDaForma {
  resultado: "V" | "E" | "D";
  adversario: string;
  mando: "casa" | "fora";
  gols_time: number;
  gols_adversario: number;
  data: string;
  colocacao_adversario?: number | null;
}

export interface Sequencia {
  tipo: "invicto" | "sem_vencer" | string;
  contagem: number;
}

export interface Arbitro {
  nome: string;
  jogos: number;
  fator: number;
}

export interface Extra {
  casa: number;
  fora: number;
  total: number;
  linhas: Record<string, Chance>;
  arbitro?: Arbitro | null;
}

export interface Jogo {
  fixture_id: number;
  utc_date: string;
  league: string;
  league_code: string;
  league_curto: string;
  league_nome: string;
  home: string;
  away: string;
  home_short: string;
  away_short: string;
  home_crest?: string | null;
  away_crest?: string | null;

  lambda_home: number;
  lambda_away: number;
  expected_total: number;
  ht_expected: number;
  sh_expected: number;

  home_win: Chance;
  draw: Chance;
  away_win: Chance;
  over_0_5: Chance;
  over_1_5: Chance;
  over_2_5: Chance;
  over_3_5: Chance;
  over_4_5: Chance;
  under_2_5: Chance;
  btts: Chance;
  home_scores: Chance;
  away_scores: Chance;
  home_clean_sheet: Chance;
  away_clean_sheet: Chance;
  ht_over_0_5: Chance;
  gol_nos_dois_tempos: Chance;

  highlight?: Destaque | null;
  deltas?: Partial<Record<string, number | null>>;
  intervals?: Partial<Record<string, Intervalo>>;
  extras?: { escanteios?: Extra | null; cartoes?: Extra | null } | null;
  why?: string[];

  tag: string;
  tag_label: string;
  confidence: Confianca;
  confidence_text?: string;

  home_games: number;
  away_games: number;
  home_games_eff: number;
  away_games_eff: number;

  home_colocacao?: number | null;
  away_colocacao?: number | null;
  home_forma?: JogoDaForma[] | null;
  away_forma?: JogoDaForma[] | null;
  home_sequencia?: Sequencia | null;
  away_sequencia?: Sequencia | null;
  home_saldo_recente?: number | null;
  away_saldo_recente?: number | null;
}

// ----------------------------------------------------------- destaques.json

export interface ItemDestaque {
  fixture_id: number;
  chave: string;
  familia: string;
  mercado: string;
  prob: Chance;
  base: Chance | null;
  delta: number | null;
  lo: Chance | null;
  hi: Chance | null;
}

export interface FaixaDeAcerto {
  faixa: string;
  entradas: number;
  previsto: Chance;
  bateu: Chance;
}

export interface Destaques {
  minimo: number;
  destaques: ItemDestaque[];
  acerto?: { faixas?: FaixaDeAcerto[] } | null;
}

// ---------------------------------------------------------- resultados.json

export interface ResumoDaRodada {
  jogos: number;
  gols: number;
  gols_por_jogo: number;
  over_2_5: Chance;
  btts: Chance;
  casa_venceu: Chance;
  empates: Chance;
}

export interface JogoEncerrado {
  fixture_id: number;
  casa: string;
  fora: string;
  gols_casa: number;
  gols_fora: number;
  total: number;
  previmos?: { gols_esperados: number } | null;
}

export interface RodadaEncerrada {
  numero?: number | null;
  numero_exato: boolean;
  de: string;
  ate: string;
  resumo: ResumoDaRodada;
  diferenca_de_gols: number | null;
  jogos: JogoEncerrado[];
}

export interface Campeonato {
  liga: string;
  temporada?: ResumoDaRodada | null;
  rodadas: RodadaEncerrada[];
  ultimo_jogo: string;
}

export interface Resultados {
  campeonatos: Campeonato[];
}

// ------------------------------------------------------------- revisao.json

export type Veredito =
  | "dentro do esperado"
  | "fora do esperado"
  | "erro sistemático"
  | "poucos jogos"
  | string;

export interface GolsRevisados {
  por_jogo_esperado: number;
  por_jogo_saiu: number;
  veredito: Veredito;
}

export interface SurpresaRevisada {
  real: number;
  esperada: number;
  veredito: Veredito;
}

export interface MercadoRevisado {
  mercado: string;
  jogos: number;
  previsto: Chance;
  aconteceu: Chance;
  veredito: Veredito;
}

export interface ResumoRevisado {
  jogos: number;
  gols?: GolsRevisados | null;
  surpresa_1x2?: SurpresaRevisada | null;
  mercados: MercadoRevisado[];
}

export interface JogoRevisado {
  data: string;
  casa: string;
  fora: string;
  gols_casa: number;
  gols_fora: number;
  gols_esperados: number | null;
  chance_do_resultado: Chance | null;
  rotulo?: string | null;
}

export interface LigaRevisada {
  liga: string;
  ultimo_jogo: string;
  competicoes?: string[];
  acumulado: ResumoRevisado;
  rodadas: { de: string; ate: string; resumo: ResumoRevisado; jogos: JogoRevisado[] }[];
}

export interface Revisao {
  ligas: LigaRevisada[];
  jogos: number;
}

// ---------------------------------------------------------- desempenho.json

export interface Metrica {
  mercado: string;
  jogos: number;
  brier: number;
  log_loss: number;
  ganho: number;
}

export interface MercadoConferido {
  chave?: string;
  rotulo?: string;
  faixa?: string;
  jogos: number;
  previsto: Chance;
  aconteceu: Chance;
  veredito: Veredito;
}

export interface Desempenho {
  metricas: Metrica[] | null;
  calibracao: { faixa: string; jogos: number; previsto: Chance; observado: Chance }[] | null;
  mercados: {
    conferidos: number;
    pendentes: number;
    faixas: MercadoConferido[];
    mercados: MercadoConferido[];
  } | null;
  recalibracao: {
    medicao: {
      mercado: string;
      jogos: number;
      previsto: Chance | null;
      aconteceu: Chance | null;
      inclinacao: number | null;
      veredito: string;
    }[];
    ajuste?: { quando?: string | null } | null;
    novo?: { mercados: string[] } | null;
  } | null;
}

// ------------------------------------------------------ /api/ao-vivo (servidor)

export type Fase = "antes" | "1t" | "intervalo" | "2t" | "fim" | "adiado";

export interface EventoAoVivo {
  tipo: string;
  texto: string;
  minuto: string;
  placar: [number, number];
  quando: string;
  chances: Record<string, Chance>;
}

export interface JogoAoVivo {
  id: number;
  liga: string;
  casa: string;
  fora: string;
  inicio: string;
  fase: Fase;
  minuto: string;
  placar: [number, number];
  placar_1t?: [number, number] | null;
  antes: Record<string, Chance>;
  agora: Record<string, number>;
  eventos: EventoAoVivo[];
}

export interface AoVivo {
  atualizado_em?: string;
  proxima_leitura?: string | null;
  encerrado?: boolean;
  mercados?: { chave: string; rotulo: string }[];
  jogos: JogoAoVivo[];
  erro?: string;
}
