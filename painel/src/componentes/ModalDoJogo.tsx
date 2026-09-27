// Um jogo encerrado inteiro, num modal: o placar ao lado do que o modelo
// previu, cada mercado conferido, os numeros e os lances do FotMob e a
// escalacao. Vem do banco (/api/jogo/<id>), entao continua la depois que o
// jogo sai da aba Ao vivo.
//
// Qualquer tela abre com abrirJogo(id); o modal mora uma vez so, no App.

import { type KeyboardEvent, useEffect, useRef, useState } from "react";
import { useJogo } from "../api/consultas";
import type { EstatisticasAoVivo, JogoDetalhado, Lance, MercadoDoJogo } from "../api/tipos";
import { pct, quando } from "../util/numeros";
import { ElencoDoJogo } from "./Elenco";
import { Estatisticas, LinhaDoTempo } from "./LancesAoVivo";

const EVENTO = "abrir-jogo";

export function abrirJogo(id: number) {
  window.dispatchEvent(new CustomEvent<number>(EVENTO, { detail: id }));
}

// Uma linha de jogo que abre o modal: clique, Enter ou espaco.
export function propsDeAbrir(id: number) {
  return {
    role: "button", tabIndex: 0, title: "ver o jogo completo",
    onClick: () => abrirJogo(id),
    onKeyDown: (e: KeyboardEvent) => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); abrirJogo(id); }
    },
  };
}

function Resultado({ j }: { j: JogoDetalhado }) {
  const [gc, gf] = j.placar ?? [null, null];
  const saiu = gc === null || gf === null ? null : gc > gf ? "casa" : gc === gf ? "empate" : "fora";
  const [lc, lf] = j.gols_esperados;
  const opcoes = [
    ["casa", j.casa, j.chances.casa],
    ["empate", "Empate", j.chances.empate],
    ["fora", j.fora, j.chances.fora],
  ] as const;
  return (
    <>
      <div className="mj-placar">
        <span className="mj-time">{j.casa}</span>
        <b>{j.placar ? `${gc}–${gf}` : "–"}</b>
        <span className="mj-time">{j.fora}</span>
      </div>
      {lc != null && lf != null && (
        <p className="mj-previmos">
          O modelo esperava <b>{(lc + lf).toFixed(2).replace(".", ",")}</b> gols
          ({lc.toFixed(2).replace(".", ",")} × {lf.toFixed(2).replace(".", ",")}).
        </p>
      )}
      <div className="mj-1x2">
        {opcoes.map(([chave, nome, p]) => (
          <span key={chave} className={saiu === chave ? "saiu" : ""}>
            {nome} <b>{p == null ? "–" : pct(p)}</b>
          </span>
        ))}
      </div>
    </>
  );
}

// Dos mercados que o modelo via como provaveis, quantos bateram: e a
// pergunta que cada jogo responde sozinho.
function ResumoDosMercados({ mercados }: { mercados: MercadoDoJogo[] }) {
  const conferidos = mercados.filter(m => m.bateu !== null && m.bateu !== undefined);
  if (!conferidos.length) return null;
  const faixas = [[0.7, 1.01, "acima de 70%"], [0.5, 0.7, "de 50% a 70%"]] as const;
  return (
    <p className="mj-resumo">
      {faixas.map(([minimo, teto, rotulo]) => {
        const na = conferidos.filter(m => m.prob >= minimo && m.prob < teto);
        if (!na.length) return null;
        const bateram = na.filter(m => m.bateu).length;
        return <span key={rotulo}>Mercados {rotulo}: <b>{bateram} de {na.length}</b> bateram. </span>;
      })}
    </p>
  );
}

function Mercados({ mercados }: { mercados: MercadoDoJogo[] }) {
  if (!mercados.length) return null;
  return (
    <>
      <div className="painel-titulo">Cada mercado<i>a chance de antes do jogo e o que aconteceu</i></div>
      <ResumoDosMercados mercados={mercados} />
      <div className="mj-mercados">
        <table>
          <tbody>
            {mercados.map(m => (
              <tr key={m.chave} className={m.bateu ? "bateu" : m.bateu === false ? "nao" : ""}>
                <td>{m.rotulo}</td>
                <td className="num">{pct(m.prob)}</td>
                <td className="mj-marca">{m.bateu ? "✓" : m.bateu === false ? "✗" : "…"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

// Os cartoes contados pelos lances, quando ha lances: em algumas ligas a
// estatistica do FotMob vem zerada com cartao na linha do tempo.
function comCartoesDosLances(j: JogoDetalhado): EstatisticasAoVivo | null | undefined {
  if (!j.lances?.length) return j.estatisticas;
  const conta = (tipo: Lance["tipo"]): [number, number] => [
    j.lances!.filter(l => l.tipo === tipo && l.lado === "casa").length,
    j.lances!.filter(l => l.tipo === tipo && l.lado === "fora").length,
  ];
  return { ...j.estatisticas, amarelos: conta("amarelo"), vermelhos: conta("vermelho") };
}

function Conteudo({ id }: { id: number }) {
  const { data: j, error, isLoading } = useJogo(id);
  if (isLoading) return <p className="mj-aviso">Carregando o jogo…</p>;
  if (error || !j) return <p className="mj-aviso">Não deu para abrir este jogo: {String(error?.message ?? "")}</p>;
  const casa = j.casa ?? "Mandante";
  const fora = j.fora ?? "Visitante";
  return (
    <>
      <div className="mj-topo">
        <span>{j.liga} · {quando(j.data)}</span>
        {j.arbitro && <span>Árbitro: {j.arbitro}</span>}
      </div>
      <Resultado j={j} />
      <Estatisticas e={comCartoesDosLances(j)} />
      {j.lances?.length
        ? <><div className="painel-titulo">Lances</div><LinhaDoTempo lances={j.lances} /></>
        : !j.estatisticas && <p className="mj-aviso">Sem lances e números deste jogo: a liga não tem a página no FotMob, ou o pipeline ainda não passou por ele.</p>}
      <ElencoDoJogo casa={casa} fora={fora} nota=""
        escalacao={j.escalacao ?? j.escalacao_prevista} desfalques={j.desfalques} />
      <Mercados mercados={j.mercados} />
    </>
  );
}

export function ModalDoJogo() {
  const [id, setId] = useState<number | null>(null);
  const dialogo = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const abrir = (e: Event) => setId((e as CustomEvent<number>).detail);
    window.addEventListener(EVENTO, abrir);
    return () => window.removeEventListener(EVENTO, abrir);
  }, []);

  useEffect(() => {
    const d = dialogo.current;
    if (!d) return;
    if (id !== null && !d.open) d.showModal();
    if (id === null && d.open) d.close();
  }, [id]);

  return (
    <dialog ref={dialogo} className="modal-jogo" onClose={() => setId(null)}
      onClick={e => { if (e.target === e.currentTarget) setId(null); }}>
      <div className="mj-caixa">
        <button className="mj-fechar" aria-label="Fechar" onClick={() => setId(null)}>×</button>
        {id !== null && <Conteudo id={id} />}
      </div>
    </dialog>
  );
}
