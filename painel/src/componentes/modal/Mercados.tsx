// Os mercados do jogo no modal: os mais provaveis como passos conferidos
// e, recolhidos, todos, por familia. A conferencia oficial quando ja
// veio; antes dela, a provisoria pelo ao vivo.

import type { JogoAoVivo, JogoDetalhado, MercadoDoJogo } from "../../api/tipos";
import { umaParte } from "../../util/conferir";
import { pct } from "../../util/numeros";
import { passo } from "../../util/passos";

type EstadoDoMercado = "bateu" | "caiu" | "batendo" | "faltando" | "esperando";

// A conferencia oficial, quando ja veio; senao, a provisoria pelo ao vivo.
function estadoDo(m: MercadoDoJogo, vivo?: JogoAoVivo): EstadoDoMercado {
  if (m.bateu === true) return "bateu";
  if (m.bateu === false) return "caiu";
  if (vivo && vivo.fase !== "antes") {
    const e = umaParte(m.chave, vivo).estado;
    if (e !== "sem_dado") return e;
  }
  return "esperando";
}

const MARCA: Record<EstadoDoMercado, string> = {
  bateu: "✓",
  caiu: "✗",
  batendo: "•",
  faltando: "•",
  esperando: "…",
};

function PassoDoMercado({ m, j, vivo }: { m: MercadoDoJogo; j: JogoDetalhado; vivo?: JogoAoVivo }) {
  const p = passo(m.chave, j.casa ?? "Mandante", j.fora ?? "Visitante");
  const estado = estadoDo(m, vivo);
  return (
    <li className={`bt-passo ${estado}`}>
      <span className="bt-ponto" role="img" aria-label={estado} />
      <div className="bt-passo-texto">
        <b>{p.mercado ? p.linha : m.rotulo}</b>
        <span>{p.mercado || m.familia}</span>
      </div>
      <span className="mj2-prob">{pct(m.prob)}</span>
    </li>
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
    <section className="bt-jogo">
      <div className="av2-titulo mj2-titulo">
        <span>
          Os mais prováveis<i>chance de antes do jogo</i>
        </span>
        {decididos > 0 && (
          <b>
            {bateram} de {decididos} bateram
          </b>
        )}
      </div>
      <ol className="bt-passos">
        {lista.map(m => (
          <PassoDoMercado key={m.chave} m={m} j={j} vivo={vivo} />
        ))}
      </ol>
    </section>
  );
}

// Todos os mercados, recolhidos: por familia ("Total de gols", "Escanteios"...),
// cada linha com a chance e o que aconteceu.
export function TodosOsMercados({ j, vivo }: { j: JogoDetalhado; vivo?: JogoAoVivo }) {
  if (!j.mercados.length) return null;
  const casa = j.casa ?? "Mandante";
  const fora = j.fora ?? "Visitante";
  const grupos = new Map<string, { linha: string; m: MercadoDoJogo }[]>();
  for (const m of j.mercados) {
    const p = passo(m.chave, casa, fora);
    const grupo = p.mercado || m.familia;
    const linhas = grupos.get(grupo) ?? [];
    linhas.push({ linha: p.mercado ? p.linha : m.rotulo, m });
    grupos.set(grupo, linhas);
  }
  return (
    <details className="bt-jogo mj2-todos">
      <summary>Todos os {j.mercados.length} mercados</summary>
      <div className="mj2-grupos">
        {[...grupos].map(([grupo, linhas]) => (
          <div key={grupo} className="mj2-grupo">
            <div className="av2-titulo">{grupo}</div>
            <ul>
              {linhas.map(({ linha, m }) => {
                const estado = estadoDo(m, vivo);
                return (
                  <li key={m.chave} className={estado}>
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
