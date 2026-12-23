// Um lado do confronto: escudo, nome, mando, colocacao e forma recente.

import type { JogoDaForma, JogoDaLista, Sequencia } from "../../api/tipos";
import { cx } from "../../ui/cx";
import { sinal } from "../../util/numeros";
import { Escudo } from "../basicos";
import css from "./Jogo.module.css";

const CLASSE_DA_FORMA = { V: "bom", E: "alerta", D: "ruim" } as const;
const NOME_DA_FORMA = { V: "Vitória", E: "Empate", D: "Derrota" } as const;

function Forma({ jogos }: { jogos?: JogoDaForma[] | null }) {
  if (!jogos?.length) return null;
  return (
    <span className={css.forma}>
      {jogos.map((jogo, i) => {
        // Sem a colocacao do adversario, "venceu" nao diz se foi contra o lider.
        const colocacao = jogo.colocacao_adversario
          ? ` (${jogo.colocacao_adversario}º colocado)`
          : "";
        const titulo =
          `${NOME_DA_FORMA[jogo.resultado]} ${jogo.gols_time}-${jogo.gols_adversario}` +
          ` vs ${jogo.adversario}${colocacao} · ${jogo.mando === "casa" ? "em casa" : "fora"}`;
        return (
          <i
            key={i}
            className={cx(css.formaPonto, css[CLASSE_DA_FORMA[jogo.resultado] ?? ""])}
            title={titulo}
          >
            {jogo.resultado}
          </i>
        );
      })}
    </span>
  );
}

function ResumoDeForma({
  sequencia,
  saldo,
}: {
  sequencia?: Sequencia | null;
  saldo?: number | null;
}) {
  if (!sequencia || saldo === undefined || saldo === null) return null;
  const texto =
    sequencia.tipo === "invicto"
      ? `Invicto há ${sequencia.contagem} jogos`
      : `${sequencia.contagem} jogos sem vencer`;
  return (
    <span className={css.resumoForma}>
      {/* Um jogo so nao e sequencia. */}
      {sequencia.contagem > 1 && `${texto} · `}
      <span className="junto">saldo {sinal(saldo)}</span>
    </span>
  );
}

export function Lado({ j, lado }: { j: JogoDaLista; lado: "home" | "away" }) {
  const casa = lado === "home";
  const colocacao = casa ? j.home_colocacao : j.away_colocacao;
  return (
    <div className={cx(css.lado, casa ? css.dono : css.visita)}>
      <Escudo url={casa ? j.home_crest : j.away_crest} />
      <div>
        <div className={css.nomeTime}>{casa ? j.home_short : j.away_short}</div>
        <span className={css.mando}>
          {!casa && colocacao ? <span className={css.colocacao}>{colocacao}º · </span> : null}
          {casa ? "em casa" : "visitante"}
          {casa && colocacao ? <span className={css.colocacao}> · {colocacao}º</span> : null}
        </span>
        <Forma jogos={casa ? j.home_forma : j.away_forma} />
        <ResumoDeForma
          sequencia={casa ? j.home_sequencia : j.away_sequencia}
          saldo={casa ? j.home_saldo_recente : j.away_saldo_recente}
        />
      </div>
    </div>
  );
}
