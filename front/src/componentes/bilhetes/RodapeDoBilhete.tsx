// O rodape do card do bilhete: o que o modelo deu (a chance), quantas
// condicoes ja bateram e o que o bilhete faz na banca (com a aposta e quanto
// paga). Era "Aposta / Volta se bater / situacao" (09/10/2026).

import type { CSSProperties } from "react";
import type { Bilhete } from "../../api/tipos";
import cartaoCss from "../../ui/cartao.module.css";
import { cx } from "../../ui/cx";
import { andamento } from "../../util/bilhetes";
import { num, pct } from "../../util/numeros";
import type { JogosAoVivo } from "./CartaoDoBilhete";

function Barra({ cheia, classe }: { cheia: number; classe?: string }) {
  const largura = `${Math.round(Math.max(0, Math.min(1, cheia)) * 100)}%`;
  return (
    <i
      className={cx(cartaoCss.btMini, classe ? cartaoCss[classe] : undefined)}
      style={{ "--largura": largura } as CSSProperties}
    >
      <i />
    </i>
  );
}

export function RodapeDoBilhete({
  b,
  jogos,
  classe,
  situacao,
  movimento,
  paga,
}: {
  b: Bilhete;
  jogos: JogosAoVivo;
  classe: string;
  situacao: string;
  movimento: string;
  paga: number | null;
}) {
  const { feitos, total } = andamento(b, jogos);
  return (
    <footer className={cartaoCss.btRodape}>
      <div>
        <span>Modelo deu</span>
        <b>{b.chance != null ? pct(b.chance) : "–"}</b>
        <Barra cheia={b.chance ?? 0} />
      </div>
      <div>
        <span>Batidas</span>
        <b>{total ? `${feitos} de ${total}` : "–"}</b>
        <Barra cheia={total ? feitos / total : 0} classe={classe} />
      </div>
      <div className={cx(cartaoCss.btSituacao, cartaoCss[classe])}>
        <span>{situacao}</span>
        <b>{movimento}</b>
        <span>
          aposta {b.aposta != null ? num(b.aposta, 2) : "–"} ·{" "}
          <span className="junto">
            paga {paga && b.aposta != null ? num(b.aposta * paga, 2) : "–"}
          </span>
        </span>
      </div>
    </footer>
  );
}
