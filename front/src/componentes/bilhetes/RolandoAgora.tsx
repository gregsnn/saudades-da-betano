// A faixa dos jogos que estao rolando e tem bilhete no dia: minuto e placar.
// So aparece quando ha algum (09/10/2026).

import type { Bilhete } from "../../api/tipos";
import { RODANDO } from "../../util/aovivo";
import css from "./bilhetes.module.css";
import type { JogosAoVivo } from "./CartaoDoBilhete";

export function RolandoAgora({ bilhetes, jogos }: { bilhetes: Bilhete[]; jogos: JogosAoVivo }) {
  const ids = new Set(bilhetes.flatMap(b => b.selecoes.map(s => s.fixture_id)));
  const rolando = [...ids].flatMap(id => {
    const j = jogos.get(id);
    return j && RODANDO.has(j.fase) ? [j] : [];
  });
  if (!rolando.length) return null;
  return (
    <p className={css.blExplica}>
      <b>Rolando agora: </b>
      {rolando
        .map(j => `${j.casa} x ${j.fora} ${j.minuto} ${j.placar[0]}x${j.placar[1]}`)
        .join(" · ")}
    </p>
  );
}
