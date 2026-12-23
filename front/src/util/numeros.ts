// Formatos de numero e data, e a conta de Poisson que a tela faz a partir
// dos gols esperados (os lambdas ja vem prontos do Python).

export const pct = (v: number) => `${Math.round(v * 100)}%`;

// Numero com virgula, como se le no Brasil (1,5 e nao 1.5).
export const num = (v: number, casas = 1) => v.toFixed(casas).replace(".", ",");

// A cotacao digitada, "1,85" ou "1.85" -> 1.85; o que nao e cotacao, null (os
// limites sao os da rota /api/cotacao).
export function lerCotacao(texto: string) {
  const limpo = texto.trim().replace(",", ".");
  const valor = /^\d+(\.\d*)?$/.test(limpo) ? Number(limpo) : 0;
  return valor > 1 && valor <= 10_000 ? valor : null;
}

export function sinal(pontos: number) {
  return `${pontos > 0 ? "+" : ""}${pontos}`;
}

export function quando(iso: string) {
  const d = new Date(iso);
  const dia = d.toLocaleDateString("pt-BR", { weekday: "short", day: "2-digit", month: "2-digit" });
  const hora = d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  return `${dia.replace(".", "")} · ${hora}`;
}

export function hora(iso: string) {
  return new Date(iso).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
}

// "2026-09-26" -> "26/09"
export function diaMes(iso: string) {
  const [, m, d] = iso.split("-");
  return `${d}/${m}`;
}

// Quantos dias faltam para o jogo, na data local de quem esta lendo.
export function diasAte(iso: string, hoje = new Date()) {
  const so = (x: Date) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  return Math.round((so(new Date(iso)) - so(hoje)) / 86_400_000);
}

// Busca sem acento e sem caixa: quem digita "sao paulo" acha "São Paulo".
export function normalizar(texto: string | null | undefined) {
  return (texto ?? "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

function distPoisson(media: number, teto: number) {
  const saida: number[] = [];
  let termo = Math.exp(-media);
  for (let k = 0; k <= teto; k++) {
    saida.push(termo);
    termo *= media / (k + 1);
  }
  return saida;
}

// A chance de cada placar ate teto x teto. Sem normalizar: o que passa do teto
// fica de fora, e a celula mostra a mesma chance que o servidor manda.
export function matrizPlacares(lc: number, lf: number, teto: number) {
  const casa = distPoisson(lc, teto);
  const fora = distPoisson(lf, teto);
  return casa.map(c => fora.map(f => c * f));
}

// Quantos gols saem no jogo: 0, 1, 2, 3, 4, 5 ou mais.
export function distTotal(lc: number, lf: number) {
  const d = distPoisson(lc + lf, 14);
  return [...d.slice(0, 5), d.slice(5).reduce((a, b) => a + b, 0)];
}
