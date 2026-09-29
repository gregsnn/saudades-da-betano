// Quem joga e quem esta fora, da pagina do jogo no FotMob
// (fonte_fotmob.resumir_antes_do_jogo). So para ler: o modelo ainda nao
// usa, porque o FotMob apaga os desfalques depois do jogo e nao ha
// historico para medir o efeito - o pipeline comecou a guardar em 27/09/2026.

import type { Desfalque, Desfalques, Escalacao, Jogo } from "../api/tipos";

const NOME_DA_ESCALACAO = {
  provavel: "Escalação provável",
  ultima: "Escalação do último jogo",
  confirmada: "Escalação confirmada",
} as const;

const NOME_DO_MOTIVO = { lesao: "lesão", suspensao: "suspensão", outro: "fora" } as const;

function ListaDeDesfalques({ lista }: { lista: Desfalque[] }) {
  if (!lista.length) return <p className="elenco-vazio">ninguém fora, pelo que o FotMob sabe</p>;
  return (
    <ul className="elenco-desfalques">
      {lista.map((d, i) => (
        <li key={i}>
          <b>{d.jogador}</b>{" "}
          <i className={`elenco-motivo ${d.motivo}`}>{NOME_DO_MOTIVO[d.motivo]}</i>
          {d.volta && <span className="elenco-volta"> · volta: {d.volta}</span>}
        </li>
      ))}
    </ul>
  );
}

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
  const temDesfalque = !!desfalques && desfalques.casa.length + desfalques.fora.length > 0;
  if (!temDesfalque && !escalacao) return null;
  const lados = [
    { nome: casa, fora: desfalques?.casa ?? [], time: escalacao?.casa },
    { nome: fora, fora: desfalques?.fora ?? [], time: escalacao?.fora },
  ];
  return (
    <>
      <div className="painel-titulo">
        {escalacao ? NOME_DA_ESCALACAO[escalacao.tipo] : "Desfalques"}
        <i>do FotMob{nota ? ` · ${nota}` : ""}</i>
      </div>
      <div className="elenco">
        {lados.map(l => (
          <div key={l.nome} className="elenco-lado">
            <div className="elenco-time">
              {l.nome}
              {l.time?.formacao && <i> {l.time.formacao}</i>}
            </div>
            {l.time && <p className="elenco-titulares">{l.time.titulares.join(", ")}</p>}
            {desfalques && <ListaDeDesfalques lista={l.fora} />}
          </div>
        ))}
      </div>
    </>
  );
}
