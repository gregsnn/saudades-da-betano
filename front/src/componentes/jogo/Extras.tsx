// Escanteios e cartoes do jogo: o total, cada lado e o arbitro.

import type { Extra, Jogo } from "../../api/tipos";
import painelCss from "../../ui/painel.module.css";
import { num, pct } from "../../util/numeros";
import css from "./CardAberto.module.css";

function ParteExtra({ j, dados, titulo }: { j: Jogo; dados?: Extra | null; titulo: string }) {
  if (!dados) return null;
  const a = dados.arbitro;
  return (
    <div className={css.extra}>
      <div className={css.extraTopo}>
        <b>{num(dados.total, 1)}</b> {titulo}{" "}
        <i>
          {num(dados.casa, 1)} do {j.home_short} · {num(dados.fora, 1)} do {j.away_short}
        </i>
        {a && (
          <>
            {" "}
            <i>
              com {a.nome} ({a.jogos} jogos): {a.fator >= 1 ? "+" : ""}
              {Math.round((a.fator - 1) * 100)}%
            </i>
          </>
        )}
      </div>
      <div className={css.extraLinhas}>
        {Object.entries(dados.linhas).map(([n, p]) => (
          <span key={n}>
            <i>+{n.replace(".", ",")}</i> {pct(p)}
          </span>
        ))}
      </div>
    </div>
  );
}

export function Extras({ j }: { j: Jogo }) {
  if (!j.extras) return null;
  return (
    <>
      <div className={painelCss.painelTitulo}>
        Escanteios e cartões
        <i>estimativa mais fraca que a de gols — leia como ordem de grandeza</i>
      </div>
      <div className={css.extras}>
        <ParteExtra j={j} dados={j.extras.escanteios} titulo="escanteios" />
        <ParteExtra j={j} dados={j.extras.cartoes} titulo="cartões amarelos" />
      </div>
    </>
  );
}
