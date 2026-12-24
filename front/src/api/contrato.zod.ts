/* Gerado de saida/contrato.py (ferramentas/contrato.py + npm run contrato). Nao edite. */

import { z } from "zod/mini";

export const AjusteDeCalibracao = z.object({
  "quando": z.optional(z.nullable(z.string())),
});

export const AjusteNovo = z.object({
  "mercados": z.array(z.string()),
});

export const EstadoDoBilhete = z.object({
  "colocado": z.number(),
  "decidido_em": z.optional(z.nullable(z.string())),
  "fase": z.enum(["decidido", "rolando", "esperando"]),
  "provisorio": z.optional(z.nullable(z.enum(["bateu", "caiu", "anulado"]))),
  "resultado": z.enum(["bateu", "caiu", "anulado", "rolando", "esperando"]),
  "voltou": z.number(),
});

export const Avaliacao = z.object({
  "estado": z.enum(["bateu", "caiu", "batendo", "faltando"]),
  "texto": z.string(),
});

export const EstatisticasAoVivo = z.object({
  "amarelos": z.optional(z.nullable(z.tuple([z.int(), z.int()]))),
  "chutes": z.optional(z.nullable(z.tuple([z.int(), z.int()]))),
  "chutes_no_gol": z.optional(z.nullable(z.tuple([z.int(), z.int()]))),
  "defesas": z.optional(z.nullable(z.tuple([z.int(), z.int()]))),
  "escanteios": z.optional(z.nullable(z.tuple([z.int(), z.int()]))),
  "faltas": z.optional(z.nullable(z.tuple([z.int(), z.int()]))),
  "grandes_chances": z.optional(z.nullable(z.tuple([z.int(), z.int()]))),
  "impedimentos": z.optional(z.nullable(z.tuple([z.int(), z.int()]))),
  "posse": z.optional(z.nullable(z.tuple([z.int(), z.int()]))),
  "vermelhos": z.optional(z.nullable(z.tuple([z.int(), z.int()]))),
  "xg": z.optional(z.nullable(z.tuple([z.number(), z.number()]))),
});

export const EventoAoVivo = z.object({
  "chances": z.record(z.string(), z.number()),
  "minuto": z.string(),
  "placar": z.tuple([z.int(), z.int()]),
  "quando": z.string(),
  "texto": z.string(),
  "tipo": z.string(),
});

export const Lance = z.object({
  "jogador": z.string(),
  "lado": z.enum(["casa", "fora"]),
  "minuto": z.string(),
  "placar": z.tuple([z.int(), z.int()]),
  "tipo": z.enum(["gol", "gol_contra", "amarelo", "vermelho"]),
});

export const Passo = z.object({
  "alvo": z.optional(z.nullable(z.int())),
  "chave": z.string(),
  "conta": z.optional(z.nullable(z.string())),
  "familia": z.optional(z.nullable(z.string())),
  "linha": z.string(),
  "mais": z.optional(z.nullable(z.boolean())),
  "mercado": z.string(),
  "quem": z.optional(z.nullable(z.enum(["total", "casa", "fora"]))),
});

export const JogoAoVivo = z.object({
  "agora": z.record(z.string(), z.number()),
  "antes": z.record(z.string(), z.number()),
  "casa": z.string(),
  "conferencia": z.record(z.string(), Avaliacao),
  "contagens": z.record(z.string(), z.tuple([z.int(), z.int()])),
  "escudos": z.optional(z.nullable(z.tuple([z.nullable(z.string()), z.nullable(z.string())]))),
  "estatisticas": z.optional(z.nullable(EstatisticasAoVivo)),
  "eventos": z.array(EventoAoVivo),
  "fase": z.enum(["antes", "1t", "intervalo", "2t", "fim", "adiado"]),
  "fora": z.string(),
  "id": z.int(),
  "inicio": z.string(),
  "lances": z.optional(z.nullable(z.array(Lance))),
  "liga": z.string(),
  "mercados": z.optional(z.array(z.string())),
  "minuto": z.string(),
  "passos": z.record(z.string(), Passo),
  "placar": z.tuple([z.int(), z.int()]),
  "placar_1t": z.optional(z.nullable(z.tuple([z.int(), z.int()]))),
  "rolando": z.boolean(),
});

export const AoVivo = z.object({
  "atualizado_em": z.optional(z.nullable(z.string())),
  "bilhetes": z.record(z.string(), EstadoDoBilhete),
  "encerrado": z.optional(z.nullable(z.boolean())),
  "erro": z.optional(z.nullable(z.string())),
  "jogos": z.array(JogoAoVivo),
  "proxima_leitura": z.optional(z.nullable(z.string())),
});

export const DiaDaBanca = z.object({
  "banca": z.number(),
  "dia": z.string(),
});

export const Banca = z.object({
  "atual": z.number(),
  "em_jogo": z.optional(z.number()),
  "fracao": z.number(),
  "historico": z.array(DiaDaBanca),
  "inicial": z.number(),
  "maior": z.number(),
  "menor": z.number(),
});

export const OddFinalDoBilhete = z.object({
  "chance": z.number(),
  "com_odd": z.int(),
  "prometida": z.number(),
  "sentido": z.enum(["a favor", "contra", "igual"]),
  "total": z.int(),
});

export const MomentoAoVivo = z.object({
  "minuto": z.int(),
  "placar": z.tuple([z.int(), z.int()]),
});

export const ParteDaSelecao = z.object({
  "chave": z.string(),
  "mercado": z.string(),
});

export const Selecao = z.object({
  "ao_vivo": z.optional(z.nullable(MomentoAoVivo)),
  "aproximada": z.optional(z.boolean()),
  "chave": z.string(),
  "escudos": z.optional(z.nullable(z.tuple([z.nullable(z.string()), z.nullable(z.string())]))),
  "fixture_id": z.int(),
  "inicio": z.string(),
  "jogo": z.string(),
  "liga": z.string(),
  "mercado": z.string(),
  "motivo": z.optional(z.nullable(z.string())),
  "motivo_tipo": z.optional(z.nullable(z.enum(["azar", "leitura", "indefinido", "sem_xg"]))),
  "odd_final": z.optional(z.nullable(z.number())),
  "partes": z.optional(z.nullable(z.array(ParteDaSelecao))),
  "passos": z.array(Passo),
  "placar_final": z.optional(z.nullable(z.tuple([z.int(), z.int()]))),
  "prob": z.number(),
  "roteiro": z.optional(z.nullable(z.string())),
  "situacao": z.enum(["aguardando", "bateu", "nao_bateu", "anulada"]),
});

export const Bilhete = z.object({
  "aposta": z.optional(z.nullable(z.number())),
  "chance": z.optional(z.nullable(z.number())),
  "comentario": z.optional(z.nullable(z.string())),
  "criado_em": z.string(),
  "dia": z.string(),
  "estado": EstadoDoBilhete,
  "estrategia": z.optional(z.nullable(z.string())),
  "falharam": z.optional(z.int()),
  "forma": z.enum(["simples", "múltipla", "ao vivo"]),
  "id": z.string(),
  "movimento": z.optional(z.nullable(z.number())),
  "nivel": z.enum(["barbada", "equilibrada", "zebra", "bingo"]),
  "nome": z.string(),
  "odd_final": z.optional(z.nullable(OddFinalDoBilhete)),
  "origem": z.optional(z.enum(["manual", "automatico"])),
  "pontos": z.optional(z.nullable(z.number())),
  "selecoes": z.array(Selecao),
  "situacao": z.enum(["aguardando", "bateu", "nao_bateu", "anulado"]),
  "tipo": z.optional(z.nullable(z.enum(["segura", "arriscada", "ao_vivo", "simples"]))),
  "titulo": z.optional(z.nullable(z.string())),
  "valor": z.number(),
});

export const BilheteGuardado = z.object({
  "dia": z.string(),
  "id": z.string(),
});

export const PlacarDaEstrategia = z.object({
  "apostado": z.optional(z.number()),
  "bateram": z.int(),
  "bateram_esperado": z.number(),
  "bilhetes": z.int(),
  "conferidos": z.int(),
  "desvio": z.number(),
  "desvio_apostado": z.optional(z.number()),
  "estrategia": z.string(),
  "pontos": z.number(),
  "pontos_esperados": z.number(),
  "veredito": z.optional(z.enum(["aprendendo", "dentro do esperado", "acima", "abaixo"])),
  "voltou": z.optional(z.number()),
});

export const FamiliaDeMercado = z.object({
  "aconteceu": z.number(),
  "familia": z.string(),
  "mercados": z.int(),
  "previsto": z.number(),
  "veredito": z.enum(["aprendendo", "dentro do esperado", "acima", "abaixo"]),
});

export const FaseDosBilhetes = z.object({
  "apostado": z.optional(z.number()),
  "bateram": z.int(),
  "bateram_esperado": z.number(),
  "bilhetes": z.int(),
  "conferidos": z.int(),
  "desvio": z.number(),
  "desvio_apostado": z.optional(z.number()),
  "estrategias": z.array(PlacarDaEstrategia),
  "pontos": z.number(),
  "pontos_esperados": z.number(),
  "titulo": z.string(),
  "veredito": z.optional(z.enum(["aprendendo", "dentro do esperado", "acima", "abaixo"])),
  "voltou": z.optional(z.number()),
});

export const ContraAOddFinal = z.object({
  "a_favor": z.int(),
  "contra": z.int(),
  "jogos": z.int(),
  "media": z.nullable(z.number()),
  "minimo": z.int(),
  "palpites": z.int(),
  "veredito": z.enum(["aprendendo", "sem sinal", "a favor", "contra"]),
});

export const FaixaDasSelecoes = z.object({
  "bateu": z.number(),
  "faixa": z.string(),
  "previsto": z.number(),
  "selecoes": z.int(),
});

export const FalhasDosBilhetes = z.object({
  "azar": z.int(),
  "indefinido": z.int(),
  "leitura": z.int(),
  "sem_xg": z.int(),
});

export const ResumoDosBilhetes = z.object({
  "apostado": z.optional(z.number()),
  "bateram": z.int(),
  "bateram_esperado": z.number(),
  "bilhetes": z.int(),
  "conferidos": z.int(),
  "desvio": z.number(),
  "desvio_apostado": z.optional(z.number()),
  "faixas": z.optional(z.array(FaixaDasSelecoes)),
  "falhas": z.optional(z.nullable(FalhasDosBilhetes)),
  "pontos": z.number(),
  "pontos_esperados": z.number(),
  "selecoes": z.int(),
  "selecoes_bateram": z.int(),
  "selecoes_esperado": z.number(),
  "voltou": z.optional(z.number()),
});

export const Bilhetes = z.object({
  "banca": z.optional(z.nullable(Banca)),
  "bilhetes": z.array(Bilhete),
  "estrategias": z.optional(z.array(PlacarDaEstrategia)),
  "familias": z.optional(z.array(FamiliaDeMercado)),
  "fases": z.optional(z.array(FaseDosBilhetes)),
  "odd_final": z.optional(z.nullable(ContraAOddFinal)),
  "resumo": ResumoDosBilhetes,
});

export const Previsao = z.object({
  "gols_esperados": z.number(),
});

export const JogoEncerrado = z.object({
  "casa": z.string(),
  "fixture_id": z.int(),
  "fora": z.string(),
  "gols_casa": z.int(),
  "gols_fora": z.int(),
  "previmos": z.optional(z.nullable(Previsao)),
  "total": z.int(),
});

export const ResumoDaRodada = z.object({
  "casa_venceu": z.number(),
  "empates": z.number(),
  "gols": z.int(),
  "gols_por_jogo": z.number(),
  "jogos": z.int(),
  "over_2_5": z.number(),
});

export const RodadaEncerrada = z.object({
  "ate": z.string(),
  "de": z.string(),
  "diferenca_de_gols": z.optional(z.nullable(z.number())),
  "fase": z.optional(z.nullable(z.string())),
  "jogos": z.array(JogoEncerrado),
  "numero": z.optional(z.nullable(z.int())),
  "numero_exato": z.boolean(),
  "resumo": ResumoDaRodada,
});

export const Campeonato = z.object({
  "liga": z.string(),
  "rodadas": z.array(RodadaEncerrada),
  "temporada": z.optional(z.nullable(ResumoDaRodada)),
  "ultimo_jogo": z.string(),
});

export const CampeonatoDoMenu = z.object({
  "curto": z.optional(z.nullable(z.string())),
  "liga": z.string(),
  "n": z.int(),
});

export const CampeonatosDoMenu = z.object({
  "jogos": z.array(CampeonatoDoMenu),
  "resultados": z.array(CampeonatoDoMenu),
  "revisao": z.array(CampeonatoDoMenu),
});

export const ChancesDoJogo = z.object({
  "casa": z.optional(z.nullable(z.number())),
  "empate": z.optional(z.nullable(z.number())),
  "fora": z.optional(z.nullable(z.number())),
});

export const CotacaoDaCasa = z.object({
  "aviso": z.optional(z.nullable(z.string())),
  "casas": z.optional(z.nullable(z.int())),
  "chance": z.optional(z.nullable(z.number())),
  "comparavel": z.boolean(),
  "conferido": z.optional(z.boolean()),
  "cotacao": z.optional(z.nullable(z.number())),
  "frase": z.optional(z.nullable(z.string())),
  "minima": z.optional(z.nullable(z.number())),
  "retorno": z.optional(z.nullable(z.number())),
  "veredito": z.optional(z.nullable(z.enum(["bem", "mal", "justo"]))),
  "visto_em": z.optional(z.nullable(z.string())),
});

export const FaixaDeCalibracao = z.object({
  "faixa": z.string(),
  "jogos": z.int(),
  "observado": z.number(),
  "previsto": z.number(),
});

export const MercadoConferido = z.object({
  "aconteceu": z.number(),
  "chave": z.optional(z.nullable(z.string())),
  "faixa": z.optional(z.nullable(z.string())),
  "jogos": z.int(),
  "previsto": z.number(),
  "rotulo": z.optional(z.nullable(z.string())),
  "veredito": z.string(),
});

export const TodosOsMercados = z.object({
  "conferidos": z.int(),
  "faixas": z.array(MercadoConferido),
  "mercados": z.array(MercadoConferido),
  "pendentes": z.int(),
});

export const Metrica = z.object({
  "brier": z.number(),
  "ganho": z.number(),
  "jogos": z.int(),
  "log_loss": z.number(),
  "mercado": z.string(),
});

export const MetricasPorOrigem = z.object({
  "app": z.array(Metrica),
  "odds": z.array(Metrica),
});

export const MedicaoDeCalibracao = z.object({
  "aconteceu": z.optional(z.nullable(z.number())),
  "inclinacao": z.optional(z.nullable(z.number())),
  "jogos": z.int(),
  "mercado": z.string(),
  "previsto": z.optional(z.nullable(z.number())),
  "veredito": z.string(),
});

export const Recalibracao = z.object({
  "ajuste": z.optional(z.nullable(AjusteDeCalibracao)),
  "medicao": z.array(MedicaoDeCalibracao),
  "novo": z.optional(z.nullable(AjusteNovo)),
});

export const LinhaDaRegua = z.object({
  "diferenca": z.number(),
  "fechamento": z.number(),
  "hi": z.optional(z.nullable(z.number())),
  "jogos": z.int(),
  "lo": z.optional(z.nullable(z.number())),
  "mercado": z.string(),
  "modelo": z.number(),
});

export const Regua = z.object({
  "jogos": z.int(),
  "linhas": z.array(LinhaDaRegua),
});

export const Desempenho = z.object({
  "calibracao": z.optional(z.nullable(z.array(FaixaDeCalibracao))),
  "mercados": z.optional(z.nullable(TodosOsMercados)),
  "metricas": z.optional(z.nullable(z.array(Metrica))),
  "metricas_por_origem": z.optional(z.nullable(MetricasPorOrigem)),
  "recalibracao": z.optional(z.nullable(Recalibracao)),
  "regua": z.optional(z.nullable(Regua)),
});

export const Desfalque = z.object({
  "jogador": z.string(),
  "motivo": z.enum(["lesao", "suspensao", "outro"]),
  "volta": z.optional(z.nullable(z.string())),
});

export const Desfalques = z.object({
  "casa": z.array(Desfalque),
  "fora": z.array(Desfalque),
});

export const Destaque = z.object({
  "base": z.optional(z.nullable(z.number())),
  "chave": z.string(),
  "delta": z.optional(z.nullable(z.number())),
  "market": z.string(),
  "prob": z.number(),
});

export const TimeEscalado = z.object({
  "formacao": z.optional(z.nullable(z.string())),
  "titulares": z.array(z.string()),
});

export const Escalacao = z.object({
  "casa": TimeEscalado,
  "fora": TimeEscalado,
  "tipo": z.enum(["provavel", "ultima", "confirmada"]),
});

export const GolsRevisados = z.object({
  "por_jogo_esperado": z.number(),
  "por_jogo_saiu": z.number(),
  "veredito": z.string(),
});

export const OpcaoDePalpite = z.object({
  "chance": z.number(),
  "chave": z.string(),
  "rotulo": z.string(),
});

export const GrupoDePalpites = z.object({
  "opcoes": z.array(OpcaoDePalpite),
  "titulo": z.string(),
});

export const Intervalo = z.object({
  "hi": z.number(),
  "largura": z.number(),
  "lo": z.number(),
});

export const JogoDaForma = z.object({
  "adversario": z.string(),
  "colocacao_adversario": z.optional(z.nullable(z.int())),
  "data": z.string(),
  "gols_adversario": z.int(),
  "gols_time": z.int(),
  "mando": z.enum(["casa", "fora"]),
  "resultado": z.enum(["V", "E", "D"]),
});

export const Sequencia = z.object({
  "contagem": z.int(),
  "tipo": z.string(),
});

export const PlacarProvavel = z.object({
  "casa": z.int(),
  "fora": z.int(),
  "p": z.number(),
});

export const Mercado = z.object({
  "away_win": z.number(),
  "casas": z.int(),
  "draw": z.number(),
  "gols_casa": z.number(),
  "gols_fora": z.number(),
  "home_win": z.number(),
  "over_1_5": z.optional(z.nullable(z.number())),
  "over_2_5": z.number(),
  "over_3_5": z.optional(z.nullable(z.number())),
  "placares": z.array(PlacarProvavel),
  "placares_do_modelo": z.array(PlacarProvavel),
  "visto_em": z.string(),
});

export const Jogo = z.object({
  "away": z.string(),
  "away_colocacao": z.optional(z.nullable(z.int())),
  "away_crest": z.optional(z.nullable(z.string())),
  "away_forma": z.optional(z.nullable(z.array(JogoDaForma))),
  "away_games": z.int(),
  "away_games_eff": z.number(),
  "away_saldo_recente": z.optional(z.nullable(z.int())),
  "away_sequencia": z.optional(z.nullable(Sequencia)),
  "away_short": z.string(),
  "away_win": z.number(),
  "confidence": z.enum(["alta", "media", "baixa"]),
  "confidence_text": z.optional(z.nullable(z.string())),
  "deltas": z.optional(z.nullable(z.record(z.string(), z.nullable(z.number())))),
  "desfalques": z.optional(z.nullable(Desfalques)),
  "draw": z.number(),
  "escalacao": z.optional(z.nullable(Escalacao)),
  "expected_total": z.number(),
  "fixture_id": z.int(),
  "gols_normais": z.optional(z.nullable(z.number())),
  "highlight": z.optional(z.nullable(Destaque)),
  "home": z.string(),
  "home_colocacao": z.optional(z.nullable(z.int())),
  "home_crest": z.optional(z.nullable(z.string())),
  "home_forma": z.optional(z.nullable(z.array(JogoDaForma))),
  "home_games": z.int(),
  "home_games_eff": z.number(),
  "home_saldo_recente": z.optional(z.nullable(z.int())),
  "home_sequencia": z.optional(z.nullable(Sequencia)),
  "home_short": z.string(),
  "home_win": z.number(),
  "ht_away_win": z.number(),
  "ht_draw": z.number(),
  "ht_expected": z.number(),
  "ht_home_win": z.number(),
  "ht_over_0_5": z.number(),
  "ht_over_1_5": z.number(),
  "intervals": z.optional(z.nullable(z.record(z.string(), Intervalo))),
  "lambda_away": z.number(),
  "lambda_home": z.number(),
  "league": z.string(),
  "league_code": z.string(),
  "league_curto": z.string(),
  "league_nome": z.string(),
  "mercado": z.optional(z.nullable(Mercado)),
  "over_0_5": z.number(),
  "over_1_5": z.number(),
  "over_2_5": z.number(),
  "over_3_5": z.number(),
  "over_4_5": z.number(),
  "sh_expected": z.number(),
  "tag": z.string(),
  "tag_label": z.string(),
  "under_2_5": z.number(),
  "utc_date": z.string(),
  "why": z.optional(z.nullable(z.array(z.string()))),
});

export const JogoDaLista = z.object({
  "away": z.string(),
  "away_colocacao": z.optional(z.nullable(z.int())),
  "away_crest": z.optional(z.nullable(z.string())),
  "away_forma": z.optional(z.nullable(z.array(JogoDaForma))),
  "away_saldo_recente": z.optional(z.nullable(z.int())),
  "away_sequencia": z.optional(z.nullable(Sequencia)),
  "away_short": z.string(),
  "away_win": z.number(),
  "confidence": z.enum(["alta", "media", "baixa"]),
  "draw": z.number(),
  "expected_total": z.number(),
  "fixture_id": z.int(),
  "gols_normais": z.optional(z.nullable(z.number())),
  "highlight": z.optional(z.nullable(Destaque)),
  "home": z.string(),
  "home_colocacao": z.optional(z.nullable(z.int())),
  "home_crest": z.optional(z.nullable(z.string())),
  "home_forma": z.optional(z.nullable(z.array(JogoDaForma))),
  "home_saldo_recente": z.optional(z.nullable(z.int())),
  "home_sequencia": z.optional(z.nullable(Sequencia)),
  "home_short": z.string(),
  "home_win": z.number(),
  "league": z.string(),
  "league_code": z.string(),
  "league_curto": z.string(),
  "league_nome": z.string(),
  "over_2_5": z.number(),
  "tag": z.string(),
  "tag_label": z.string(),
  "under_2_5": z.number(),
  "utc_date": z.string(),
});

export const MercadoDoJogo = z.object({
  "bateu": z.optional(z.nullable(z.boolean())),
  "chave": z.string(),
  "familia": z.string(),
  "passo": Passo,
  "prob": z.number(),
  "rotulo": z.string(),
});

export const JogoDetalhado = z.object({
  "arbitro": z.optional(z.nullable(z.string())),
  "casa": z.optional(z.nullable(z.string())),
  "chances": ChancesDoJogo,
  "data": z.string(),
  "desfalques": z.optional(z.nullable(Desfalques)),
  "destaques": z.optional(z.array(z.string())),
  "escalacao": z.optional(z.nullable(Escalacao)),
  "escalacao_prevista": z.optional(z.nullable(Escalacao)),
  "escudos": z.optional(z.nullable(z.tuple([z.nullable(z.string()), z.nullable(z.string())]))),
  "estatisticas": z.optional(z.nullable(EstatisticasAoVivo)),
  "fixture_id": z.int(),
  "fora": z.optional(z.nullable(z.string())),
  "gols_esperados": z.tuple([z.nullable(z.number()), z.nullable(z.number())]),
  "lances": z.optional(z.nullable(z.array(Lance))),
  "liga": z.optional(z.nullable(z.string())),
  "mercados": z.array(MercadoDoJogo),
  "placar": z.optional(z.nullable(z.tuple([z.int(), z.int()]))),
  "versao": z.optional(z.nullable(z.string())),
});

export const JogoRevisado = z.object({
  "casa": z.string(),
  "chance_do_resultado": z.optional(z.nullable(z.number())),
  "data": z.string(),
  "fixture_id": z.optional(z.nullable(z.int())),
  "fora": z.string(),
  "gols_casa": z.int(),
  "gols_esperados": z.optional(z.nullable(z.number())),
  "gols_fora": z.int(),
  "rotulo": z.optional(z.nullable(z.string())),
});

export const MercadoRevisado = z.object({
  "aconteceu": z.number(),
  "jogos": z.int(),
  "mercado": z.string(),
  "previsto": z.number(),
  "veredito": z.string(),
});

export const SurpresaRevisada = z.object({
  "esperada": z.number(),
  "real": z.number(),
  "veredito": z.string(),
});

export const ResumoRevisado = z.object({
  "gols": z.optional(z.nullable(GolsRevisados)),
  "jogos": z.int(),
  "mercados": z.array(MercadoRevisado),
  "surpresa_1x2": z.optional(z.nullable(SurpresaRevisada)),
});

export const RodadaRevisada = z.object({
  "ate": z.string(),
  "de": z.string(),
  "jogos": z.array(JogoRevisado),
  "resumo": ResumoRevisado,
});

export const LigaRevisada = z.object({
  "acumulado": ResumoRevisado,
  "competicoes": z.optional(z.nullable(z.array(z.string()))),
  "liga": z.string(),
  "rodadas": z.array(RodadaRevisada),
  "ultimo_jogo": z.string(),
});

export const Meta = z.object({
  "atualizado_em": z.string(),
  "campeonatos": z.optional(z.nullable(CampeonatosDoMenu)),
  "formato": z.int(),
  "ignorados": z.int(),
  "jogos": z.int(),
  "ligas": z.int(),
});

export const PalpiteEscolhido = z.object({
  "chave": z.string(),
  "fixture_id": z.int(),
});

export const PalpitesDoJogo = z.object({
  "grupos": z.array(GrupoDePalpites),
});

export const PedidoDeBilhete = z.object({
  "nome": z.optional(z.string()),
  "palpites": z.array(PalpiteEscolhido),
});

export const PreviaDoBilhete = z.object({
  "chance": z.number(),
  "cotacao": z.number(),
  "dia": z.string(),
  "falta": z.nullable(z.string()),
});

export const Resultados = z.object({
  "campeonatos": z.array(Campeonato),
});

export const Revisao = z.object({
  "jogos": z.int(),
  "ligas": z.array(LigaRevisada),
});
