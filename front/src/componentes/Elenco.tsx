// Quem joga e quem esta fora, da pagina do jogo na BSD
// (fonte_bsd.antes_do_jogo). So para ler: o modelo ainda nao usa, porque nao
// ha historico para medir o efeito - o pipeline guarda desde 27/09/2026.

import type { Desfalque, Desfalques, Escalacao, Jogo } from "../api/tipos";
import { cx } from "../ui/cx";
import painelCss from "../ui/painel.module.css";
import css from "./Elenco.module.css";

const NOME_DA_ESCALACAO = {
  provavel: "Escalação provável",
  ultima: "Escalação do último jogo",
  confirmada: "Escalação confirmada",
} as const;

const NOME_DO_MOTIVO = { lesao: "lesão", suspensao: "suspensão", outro: "fora" } as const;

function ListaDeDesfalques({ lista }: { lista: Desfalque[] }) {
  if (!lista.length) return <p className={css.elencoVazio}>ninguém fora, pelo que a BSD sabe</p>;
  return (
    <ul className={css.elencoDesfalques}>
      {lista.map((d, i) => (
        <li key={i}>
          <b>{d.jogador}</b>{" "}
          <i className={cx(css.elencoMotivo, css[d.motivo])}>{NOME_DO_MOTIVO[d.motivo]}</i>
          {d.volta && <span className={css.elencoVolta}> · volta: {d.volta}</span>}
        </li>
      ))}
    </ul>
  );
}

const temDesfalques = (d?: Desfalques | null) => !!d && d.casa.length + d.fora.length > 0;

export const temElenco = (j: Jogo) => !!j.escalacao || temDesfalques(j.desfalques);

export function Elenco({ j }: { j: Jogo }) {
  return (
    <ElencoDoJogo
      casa={j.home_short}
      fora={j.away_short}
      desfalques={j.desfalques}
      escalacao={j.escalacao}
    />
  );
}

export function ElencoDoJogo({
  casa,
  fora,
  desfalques,
  escalacao,
  nota = "o modelo ainda não leva em conta",
}: {
  casa: string;
  fora: string;
  desfalques?: Desfalques | null;
  escalacao?: Escalacao | null;
  nota?: string;
}) {
  if (!temDesfalques(desfalques) && !escalacao) return null;
  const lados = [
    { nome: casa, fora: desfalques?.casa ?? [], time: escalacao?.casa },
    { nome: fora, fora: desfalques?.fora ?? [], time: escalacao?.fora },
  ];
  return (
    <>
      <h2 className={painelCss.painelTitulo}>
        {escalacao ? NOME_DA_ESCALACAO[escalacao.tipo] : "Desfalques"}
        <i>da BSD{nota ? ` · ${nota}` : ""}</i>
      </h2>
      <div className={css.elenco}>
        {lados.map(l => (
          <div key={l.nome} className={css.elencoLado}>
            <div className={css.elencoTime}>
              {l.nome}
              {l.time?.formacao && <i> {l.time.formacao}</i>}
            </div>
            {l.time && <p className={css.elencoTitulares}>{l.time.titulares.join(", ")}</p>}
            {desfalques && <ListaDeDesfalques lista={l.fora} />}
          </div>
        ))}
      </div>
    </>
  );
}
