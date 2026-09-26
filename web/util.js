// Pecas pequenas que mais de uma aba usa: htm ligado ao Preact, busca dos
// dados, formatos de numero e data, e a conta de Poisson.

import { h } from "preact";
import { useEffect, useState } from "preact/hooks";
import htm from "htm";

// Atencao ao escrever texto com htm: quebra de linha logo depois (ou logo
// antes) de um ${...} some junto com o espaco: ${nome} seguido de quebra e
// "(" vira "nome(". Onde a quebra separa palavras, ponha ${" "} no fim da
// linha.
export const html = htm.bind(h);

// Cada aba e baixada uma vez por visita: Jogos e Destaques usam os dois o
// jogos.json, e trocar de aba nao deve baixar 2 MB de novo. Recarregar a
// pagina busca tudo de novo (o servidor responde 304 se nada mudou).
const baixados = new Map();

function baixar(aba) {
  if (!baixados.has(aba)) {
    const pedido = fetch(`/api/${aba}`).then(async r => {
      if (!r.ok) throw new Error((await r.json()).detail || r.statusText);
      return r.json();
    });
    // Falhou: esquece, para a proxima visita a aba tentar de novo.
    pedido.catch(() => baixados.delete(aba));
    baixados.set(aba, pedido);
  }
  return baixados.get(aba);
}

// Os dados de uma aba (/api/<aba>): {dados, erro}. dados e null enquanto
// carrega.
export function useDados(aba) {
  const [estado, setEstado] = useState({ dados: null, erro: null });
  useEffect(() => {
    let vivo = true;
    baixar(aba)
      .then(dados => vivo && setEstado({ dados, erro: null }))
      .catch(erro => vivo && setEstado({ dados: null, erro: String(erro.message || erro) }));
    return () => { vivo = false; };
  }, [aba]);
  return estado;
}

export function pct(v) { return Math.round(v * 100) + "%"; }

export function quando(iso) {
  const d = new Date(iso);
  const dia = d.toLocaleDateString("pt-BR", { weekday: "short", day: "2-digit",
                                              month: "2-digit" });
  const hora = d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  return dia.replace(".", "") + " · " + hora;
}

// Quantos dias faltam para o jogo, na data local de quem esta lendo.
export function diasAte(iso) {
  const so = x => new Date(x.getFullYear(), x.getMonth(), x.getDate());
  return Math.round((so(new Date(iso)) - so(new Date())) / 86400000);
}

// Busca sem acento e sem caixa: quem digita "sao paulo" acha "São Paulo".
export function normalizar(texto) {
  return (texto || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

// Os dois lambdas ja vem prontos do Python; a matriz de placares e a
// distribuicao de gols saem deles aqui, em poucas linhas de conta.
export function distPoisson(media, teto) {
  const saida = [];
  let termo = Math.exp(-media);
  for (let k = 0; k <= teto; k++) {
    saida.push(termo);
    termo *= media / (k + 1);
  }
  return saida;
}

// A chance de cada placar ate teto x teto, normalizada.
export function matrizPlacares(lc, lf, teto) {
  const casa = distPoisson(lc, teto);
  const fora = distPoisson(lf, teto);
  const grade = casa.map(c => fora.map(f => c * f));
  const soma = grade.flat().reduce((a, b) => a + b, 0);
  return grade.map(linha => linha.map(v => v / soma));
}

// Quantos gols saem no jogo: 0, 1, 2, 3, 4, 5 ou mais.
export function distTotal(lc, lf) {
  const d = distPoisson(lc + lf, 14);
  return [...d.slice(0, 5), d.slice(5).reduce((a, b) => a + b, 0)];
}

export function Escudo({ url }) {
  if (!url) return html`<div class="escudo"></div>`;
  return html`<img class="escudo" src=${url} alt="" loading="lazy"
    onError=${e => { e.currentTarget.style.visibility = "hidden"; }} />`;
}

export function Carregando({ erro }) {
  if (erro) {
    return html`<div class="empty">Não deu para carregar os dados: ${erro}</div>`;
  }
  return html`<div class="empty">Carregando…</div>`;
}
