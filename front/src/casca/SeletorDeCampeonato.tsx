// O campeonato da aba aberta, no cabecalho: uma lista agrupada por regiao
// (digitar o nome salta para ele), com a contagem de jogos e o ponto
// vermelho de quem esta rolando. Troca o endereco (navegacao.ts).

import { type IdDaAba, irPara } from "../navegacao";
import { agrupar, type ItemDoMenu, slug } from "../util/ligas";
import css from "./Casca.module.css";

export function SeletorDeCampeonato({
  aba,
  itens,
  atual,
}: {
  aba: IdDaAba;
  itens: ItemDoMenu[];
  atual: string | null;
}) {
  if (!itens.length) return null;
  return (
    <select
      className={css.seletor}
      value={atual ?? ""}
      aria-label="Campeonato"
      onChange={e => irPara(aba, e.currentTarget.value || null)}
    >
      <option value="">Todos os campeonatos</option>
      {agrupar(itens).map(g => (
        <optgroup key={g.regiao} label={g.regiao}>
          {g.itens.map(i => (
            <option key={i.liga} value={slug(i.liga)}>
              {i.aoVivo ? "● " : ""}
              {i.curto} ({i.n})
            </option>
          ))}
        </optgroup>
      ))}
    </select>
  );
}
