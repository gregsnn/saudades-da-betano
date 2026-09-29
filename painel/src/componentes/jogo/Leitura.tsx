// O que mais chama atencao no jogo: aberto (a frase) e fechado (o resumo).

import type { Jogo, JogoDaLista } from "../../api/tipos";
import { cx } from "../../ui/cx";
import { pct, sinal } from "../../util/numeros";
import css from "./Jogo.module.css";

export function Leitura({ j }: { j: Jogo }) {
  const h = j.highlight;
  if (!h || h.base === null || h.base === undefined) return null;
  const pontos = Math.round((h.delta ?? 0) * 100);
  if (Math.abs(pontos) < 3) {
    return (
      <div className={css.leitura}>
        Nada neste jogo foge do que costuma acontecer no campeonato.{" "}
        <b>Pelos números, é uma partida comum.</b>
      </div>
    );
  }
  const iv = j.intervals?.[h.chave];
  const faixa = iv ? ` (faixa ${Math.round(iv.lo * 100)}–${Math.round(iv.hi * 100)}%)` : "";
  return (
    <div className={css.leitura}>
      O que mais chama atenção: <b>{h.market}</b> tem <b>{pct(h.prob)}</b> de chance{faixa}. No{" "}
      {j.league_nome} isso acontece em {pct(h.base)} dos jogos — {Math.abs(pontos)} pontos{" "}
      {pontos > 0 ? "acima" : "abaixo"} do normal.
    </div>
  );
}

export function ResumoDestaque({ j }: { j: JogoDaLista }) {
  const h = j.highlight;
  if (!h || h.delta === null || h.delta === undefined) return null;
  const pontos = Math.round(h.delta * 100);
  if (Math.abs(pontos) < 3) return <span>nada foge do normal</span>;
  return (
    <span>
      <b>{h.market}</b>{" "}
      <span className={"junto"}>
        {pct(h.prob)}{" "}
        <i className={cx(css.delta, css.naFrase, pontos > 0 ? css.up : css.down)}>
          {sinal(pontos)}
        </i>
      </span>
    </span>
  );
}
