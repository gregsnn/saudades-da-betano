// Um bilhete na lista: uma linha compacta - como ele esta (bateu, caiu, em
// jogo, a comecar), o nome e o que ele pega (o jogo, ou quantos jogos), o selo
// de forma e nivel e quanto paga. Clicar escolhe o bilhete (o painel ao lado
// mostra o card inteiro, com cada jogo e a foto para compartilhar).

import type { Bilhete } from "../../api/tipos";
import cartaoCss from "../../ui/cartao.module.css";
import { cx } from "../../ui/cx";
import linha from "../../ui/linha.module.css";
import { type EstadosAoVivo, estadoDe } from "../../util/bilhetes";
import { num, pct } from "../../util/numeros";
import css from "./LinhaDoBilhete.module.css";

const ROTULO: Record<string, [string, string]> = {
  bateu: ["Bateu", "bom"],
  caiu: ["Caiu", "ruim"],
  rolando: ["Em jogo", "vivo"],
  esperando: ["A começar", "neutro"],
  anulado: ["Anulado", "neutro"],
};

export function LinhaDoBilhete({
  b,
  estados,
  ativa,
  aoEscolher,
}: {
  b: Bilhete;
  estados: EstadosAoVivo;
  ativa: boolean;
  aoEscolher: () => void;
}) {
  const estado = estadoDe(b, estados);
  const [rotulo, cor] = ROTULO[estado.resultado] ?? ROTULO.esperando!;
  const paga = b.chance ? 1 / b.chance : null;
  const jogos = b.selecoes.length;
  return (
    <button
      type="button"
      className={cx(linha.base, css.linha, ativa ? linha.ativa : undefined)}
      aria-pressed={ativa}
      onClick={aoEscolher}
    >
      <span className={cx(css.estado, css[cor!])}>
        {rotulo}
        {estado.provisorio && <i>provisório</i>}
      </span>
      <span className={css.nome}>
        <b>{b.titulo ?? b.estrategia ?? b.nome}</b>
        <i>{jogos === 1 ? b.selecoes[0]!.jogo : `${jogos} jogos`}</i>
      </span>
      {b.chance != null && (
        <span className={cx(cartaoCss.btTipo, cartaoCss[b.nivel], css.selo)}>
          {b.forma} · {b.nivel}
        </span>
      )}
      <span className={css.paga}>
        <b>{paga ? num(paga, 2) : "–"}</b>
        {b.chance != null && <i>{pct(b.chance)}</i>}
      </span>
    </button>
  );
}
