// Um bilhete na lista: uma linha compacta - como ele esta (bateu, caiu, a
// comecar; em jogo, quanto ja andou), o nome e o que ele pega (o jogo, ou quantos jogos), o selo
// de forma e nivel e quanto paga. Clicar escolhe o bilhete (o painel ao lado
// mostra o card inteiro, com cada jogo e a foto para compartilhar).

import type { Bilhete, JogoAoVivo } from "../../api/tipos";
import cartaoCss from "../../ui/cartao.module.css";
import { cx } from "../../ui/cx";
import linha from "../../ui/linha.module.css";
import { andamento, type EstadosAoVivo, estadoDe } from "../../util/bilhetes";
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
  jogos,
  ativa,
  aoEscolher,
}: {
  b: Bilhete;
  estados: EstadosAoVivo;
  jogos: Map<number, JogoAoVivo>;
  ativa: boolean;
  aoEscolher: () => void;
}) {
  const estado = estadoDe(b, estados);
  const [rotulo, cor] = ROTULO[estado.resultado] ?? ROTULO.esperando!;
  const paga = b.chance ? 1 / b.chance : null;
  const nJogos = b.selecoes.length;
  // Em jogo, "Em jogo" nao diz nada (o grupo ja diz): quanto ja andou.
  const anda = estado.resultado === "rolando" ? andamento(b, jogos) : null;
  return (
    <button
      type="button"
      className={cx(linha.base, css.linha, ativa ? linha.ativa : undefined)}
      aria-pressed={ativa}
      onClick={aoEscolher}
    >
      <span className={cx(css.estado, css[cor!])}>
        {anda
          ? (anda.conta ?? (anda.total > 1 ? `${anda.feitos} de ${anda.total} ✓` : rotulo))
          : rotulo}
        {anda?.relogio && <i>{anda.relogio}</i>}
        {estado.provisorio && <i>provisório</i>}
      </span>
      <span className={css.nome}>
        <b>{b.titulo ?? b.estrategia ?? b.nome}</b>
        {/* Dois bilhetes podem ter o mesmo nome e o mesmo jogo: o mercado os separa. */}
        {nJogos === 1 && <i className={css.mercado}>{b.selecoes[0]!.mercado}</i>}
        <i>{nJogos === 1 ? b.selecoes[0]!.jogo : `${nJogos} jogos`}</i>
      </span>
      {b.chance != null && (
        <span className={cx(cartaoCss.btTipo, cartaoCss[b.nivel], css.selo)}>
          {b.forma} · {b.nivel}
        </span>
      )}
      <span className={css.paga}>
        <span>
          <i>chance</i>
          <b>{b.chance != null ? pct(b.chance) : "–"}</b>
        </span>
        <span>
          <i>cotação</i>
          <b>{paga ? num(paga, 2) : "–"}</b>
        </span>
      </span>
    </button>
  );
}
