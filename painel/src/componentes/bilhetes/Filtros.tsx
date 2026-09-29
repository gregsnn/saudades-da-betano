// Os filtros da lista de bilhetes: o dia, a forma (ou os feitos a mao) e o
// nivel - os mesmos do selo de cada card. O resultado (bateu, caiu...) se
// escolhe no placar do dia (ResumoDoDia). Ate 28/09/2026 era um "tipo" so,
// que misturava forma com estrategia.

import { type Filtro, NIVEIS } from "../../util/bilhetes";
import { Escolha } from "../basicos";
import css from "./bilhetes.module.css";

const FORMAS: [Filtro["forma"], string][] = [
  ["todas", "Todas as formas"],
  ["simples", "Simples"],
  ["múltipla", "Múltiplas"],
  ["ao vivo", "Ao vivo"],
  ["manual", "Feitos à mão"],
];
const DOS_NIVEIS: [Filtro["nivel"], string][] = [
  ["todos", "Todos os níveis"],
  ...NIVEIS.map(n => [n, n[0]!.toUpperCase() + n.slice(1)] as [Filtro["nivel"], string]),
];

function rotuloDoDia(dia: string) {
  const [ano, mes, d] = dia.split("-");
  return `${d}/${mes}/${ano}`;
}

export function Filtros({
  filtro,
  dias,
  quantos,
  aoMudar,
}: {
  filtro: Filtro;
  dias: string[];
  quantos: number;
  aoMudar: (mudanca: Partial<Filtro>) => void;
}) {
  const algum =
    filtro.forma !== "todas" || filtro.nivel !== "todos" || filtro.resultado !== "todos";
  return (
    <div className={css.blFiltros}>
      <Escolha
        valor={filtro.dia}
        opcoes={dias.map(d => [d, rotuloDoDia(d)] as const)}
        aoTrocar={dia => aoMudar({ dia })}
        rotulo="Dia"
      />
      <Escolha
        valor={filtro.forma}
        opcoes={FORMAS}
        aoTrocar={forma => aoMudar({ forma: forma as Filtro["forma"] })}
        rotulo="Forma"
      />
      <Escolha
        valor={filtro.nivel}
        opcoes={DOS_NIVEIS}
        aoTrocar={nivel => aoMudar({ nivel: nivel as Filtro["nivel"] })}
        rotulo="Nível"
      />
      {algum && (
        <button
          type="button"
          className={css.blLimpar}
          onClick={() => aoMudar({ forma: "todas", nivel: "todos", resultado: "todos" })}
        >
          Limpar filtros
        </button>
      )}
      <span className={css.blContagem}>
        {quantos} {quantos === 1 ? "bilhete" : "bilhetes"}
      </span>
    </div>
  );
}
