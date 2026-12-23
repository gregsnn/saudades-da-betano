// O passo de um cartao, do jeito que um site de apostas mostra: o ponto do
// estado, a linha em destaque ("Menos de 4.5") e o mercado embaixo ("Total
// de gols"), a contagem ao vivo e, a direita, o que cada cartao quiser (a
// chance). Usado no bilhete, no jogo ao vivo e no modal. O passo e a
// contagem vem prontos do servidor (modelo/passos.py e
// modelo/conferencia_ao_vivo.contagens).

import type { CSSProperties, ReactNode } from "react";
import type { JogoAoVivo, Passo } from "../api/tipos";
import { cx } from "./cx";
import css from "./Passo.module.css";

// O estado em palavra: o que a cor do ponto quer dizer.
export const NOME_DO_ESTADO: Record<string, string> = {
  bateu: "bateu",
  caiu: "caiu",
  batendo: "batendo agora",
  faltando: "ainda falta",
  esperando: "a começar",
  anulada: "anulada",
};

export function Passos({ children }: { children: ReactNode }) {
  return <ol className={css.btPassos}>{children}</ol>;
}

// Um passo. `estado`: bateu, caiu, batendo, faltando, esperando, anulada...
// (a cor do ponto); `direita`: a coluna da direita.
export function LinhaDoPasso({
  estado,
  linha,
  mercado,
  children,
  direita,
}: {
  estado: string;
  linha: ReactNode;
  mercado: ReactNode;
  children?: ReactNode;
  direita?: ReactNode;
}) {
  return (
    <li className={cx(css.btPasso, css[estado])}>
      <span className={css.btPonto} role="img" aria-label={NOME_DO_ESTADO[estado] ?? "sem dado"} />
      <div className={css.btPassoTexto}>
        <b>{linha}</b>
        <span>{mercado}</span>
        {children}
      </div>
      {direita}
    </li>
  );
}

// Quanto ja saiu da estatistica do passo, ao vivo; null sem o numero.
export function contagemDoPasso(p: Passo, jogo?: JogoAoVivo) {
  if (!jogo || !p.familia || jogo.fase === "antes") return null;
  const par = jogo.contagens[p.familia];
  if (!par) return null;
  return p.quem === "casa" ? par[0] : p.quem === "fora" ? par[1] : par[0] + par[1];
}

// Quanto ja saiu da linha, enchendo ate o alvo. No "mais de", verde quando
// chega; no "menos de", vermelho quando estoura.
export function BarraDaLinha({ p, n }: { p: Passo; n: number }) {
  if (!p.alvo) return null;
  const chegou = n >= p.alvo;
  const estado = p.mais ? (chegou ? "bateu" : "") : chegou ? "caiu" : "dentro";
  const texto = p.mais
    ? `${Math.min(n, p.alvo)} de ${p.alvo}`
    : chegou
      ? `${n}, passou de ${p.alvo - 1}`
      : `${n} de no máximo ${p.alvo - 1}`;
  // A parte cheia vai ao CSS como numero (--cheio, de 0 a 1).
  const cheio = { "--cheio": Math.min(n / p.alvo, 1) } as CSSProperties;
  return (
    <span className={cx(css.btBarra, css[estado])} title={`${p.mercado}: ${n} até agora`}>
      <span className={css.btBarraTrilho}>
        <span className={css.btBarraCheia} style={cheio} />
      </span>
      <span className={css.btBarraTexto}>
        {texto} {p.conta ?? ""}
      </span>
    </span>
  );
}
