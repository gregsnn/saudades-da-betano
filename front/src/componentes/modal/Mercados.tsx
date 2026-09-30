// Os mercados do jogo no modal: os mais provaveis como passos conferidos
// e, recolhidos, todos, por familia. A conferencia oficial quando ja
// veio; antes dela, a provisoria pelo ao vivo.

import type { JogoAoVivo, JogoDetalhado, MercadoDoJogo } from "../../api/tipos";
import cartaoCss from "../../ui/cartao.module.css";
import { cx } from "../../ui/cx";
import { LinhaDoPasso, Passos } from "../../ui/Passo";
import { pct } from "../../util/numeros";
import css from "./modal.module.css";

type EstadoDoMercado = "bateu" | "caiu" | "batendo" | "faltando" | "esperando";

// A conferencia oficial, quando ja veio; senao, a provisoria pelo ao vivo
// (pronta no servidor: vivo.conferencia).
function estadoDo(m: MercadoDoJogo, vivo?: JogoAoVivo): EstadoDoMercado {
  if (m.bateu === true) return "bateu";
  if (m.bateu === false) return "caiu";
  return vivo?.conferencia[m.chave]?.estado ?? "esperando";
}

const MARCA: Record<EstadoDoMercado, string> = {
  bateu: "✓",
  caiu: "✗",
  batendo: "•",
  faltando: "•",
  esperando: "…",
};

function PassoDoMercado({ m, vivo }: { m: MercadoDoJogo; vivo?: JogoAoVivo }) {
  const p = m.passo;
  const estado = estadoDo(m, vivo);
  return (
    <LinhaDoPasso
      estado={estado}
      linha={p.mercado ? p.linha : m.rotulo}
      mercado={p.mercado || m.familia}
      direita={<span className={css.mj2Prob}>{pct(m.prob)}</span>}
    />
  );
}

// Os mais provaveis de antes do jogo (a mesma escolha do card do ao vivo):
// o que o modelo apontava e se aconteceu.
export function Destaques({ j, vivo }: { j: JogoDetalhado; vivo?: JogoAoVivo }) {
  const porChave = new Map(j.mercados.map(m => [m.chave, m]));
  const lista = (j.destaques ?? [])
    .map(c => porChave.get(c))
    .filter((m): m is MercadoDoJogo => !!m);
  if (!lista.length) return null;
  const estados = lista.map(m => estadoDo(m, vivo));
  const decididos = estados.filter(e => e === "bateu" || e === "caiu").length;
  const bateram = estados.filter(e => e === "bateu").length;
  return (
    <section className={cartaoCss.btJogo}>
      <div className={cx(cartaoCss.av2Titulo, css.mj2Titulo)}>
        <span>
          Os mais prováveis<i>chance de antes do jogo</i>
        </span>
        {decididos > 0 && (
          <b>
            {bateram} de {decididos} bateram
          </b>
        )}
      </div>
      <Passos>
        {lista.map(m => (
          <PassoDoMercado key={m.chave} m={m} vivo={vivo} />
        ))}
      </Passos>
    </section>
  );
}

// Todos os mercados, recolhidos: por familia ("Total de gols", "Escanteios"...),
// cada linha com a chance e o que aconteceu.
export function TodosOsMercados({ j, vivo }: { j: JogoDetalhado; vivo?: JogoAoVivo }) {
  if (!j.mercados.length) return null;
  const grupos = new Map<string, { linha: string; m: MercadoDoJogo }[]>();
  for (const m of j.mercados) {
    const p = m.passo;
    const grupo = p.mercado || m.familia;
    const linhas = grupos.get(grupo) ?? [];
    linhas.push({ linha: p.mercado ? p.linha : m.rotulo, m });
    grupos.set(grupo, linhas);
  }
  return (
    <details className={cx(cartaoCss.btJogo, css.mj2Todos)}>
      <summary>Todos os {j.mercados.length} mercados</summary>
      <div className={css.mj2Grupos}>
        {[...grupos].map(([grupo, linhas]) => (
          <div key={grupo} className={css.mj2Grupo}>
            <div className={cartaoCss.av2Titulo}>{grupo}</div>
            <ul>
              {linhas.map(({ linha, m }) => {
                const estado = estadoDo(m, vivo);
                return (
                  <li key={m.chave} className={css[estado]}>
                    <span>{linha}</span>
                    <b>{pct(m.prob)}</b>
                    <i role="img" aria-label={estado}>
                      {MARCA[estado]}
                    </i>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>
    </details>
  );
}
