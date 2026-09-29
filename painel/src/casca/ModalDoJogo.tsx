// Um jogo inteiro, num modal, no mesmo desenho dos cards de bilhete e do ao
// vivo: o placar com os escudos e o que o modelo esperava; os mercados mais
// provaveis de antes do jogo como passos, conferidos; os numeros, os lances
// e a escalacao; e, recolhidos no fim, todos os mercados, por familia. Vem
// do banco (/api/jogo/<id>), entao continua la depois que o jogo sai da aba
// Ao vivo. Enquanto o pipeline nao confere, vale a conferencia provisoria
// pelo ao vivo (quando a tela ja o trouxe).
//
// Qualquer tela abre com abrirJogo(id); o modal mora uma vez so, no App.

import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { useJogo } from "../api/consultas";
import type { AoVivo, EstatisticasAoVivo, JogoDetalhado, Lance } from "../api/tipos";
import { Estatisticas, LinhaDoTempo } from "../componentes/aovivo/LancesAoVivo";
import { ElencoDoJogo } from "../componentes/Elenco";
import { EsqueletoDeTabela } from "../componentes/Esqueletos";
import { Destaques, TodosOsMercados } from "../componentes/modal/Mercados";
import { PlacarDoJogo } from "../componentes/modal/PlacarDoJogo";
import { EVENTO_ABRIR_JOGO } from "../navegacao";
import { quando } from "../util/numeros";
import "./ModalDoJogo.css";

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
  // O ao vivo que a tela ja tem, acompanhando as leituras dela (sem pedir
  // nada a mais): placar, numeros, lances e a conferencia provisoria
  // enquanto o pipeline nao passou pelo jogo.
  const { data: aoVivo } = useQuery<AoVivo>({ queryKey: ["ao-vivo"], enabled: false });
  const vivo = aoVivo?.jogos.find(x => x.id === id);
  if (isLoading) return <EsqueletoDeTabela blocos={2} linhas={4} />;
  if (error || !j)
    return <p className="mj-aviso">Não deu para abrir este jogo: {String(error?.message ?? "")}</p>;
  const casa = j.casa ?? "Mandante";
  const fora = j.fora ?? "Visitante";
  const estatisticas = comCartoesDosLances(j) ?? vivo?.estatisticas;
  const lances = j.lances?.length ? j.lances : vivo?.lances;
  const elenco = j.escalacao ?? j.escalacao_prevista;
  const temDesfalque = !!j.desfalques && j.desfalques.casa.length + j.desfalques.fora.length > 0;
  return (
    <>
      <header className="bt-topo mj2-topo">
        <span className="bt-bola" aria-hidden="true">
          ⚽
        </span>
        <b className="bt-nome">{j.liga}</b>
        <span className="mj2-quando">
          {quando(j.data)}
          {j.arbitro && ` · Árbitro: ${j.arbitro}`}
        </span>
      </header>
      <PlacarDoJogo j={j} vivo={vivo} />
      <Destaques j={j} vivo={vivo} />
      {estatisticas && (
        <section className="bt-jogo">
          <Estatisticas e={estatisticas} />
        </section>
      )}
      {lances?.length ? (
        <section className="bt-jogo">
          <div className="av2-titulo">Lances</div>
          <LinhaDoTempo lances={lances} />
        </section>
      ) : (
        !estatisticas && (
          <p className="bt-jogo mj-aviso">
            Sem lances e números deste jogo: a liga não tem a página no FotMob, ou o pipeline ainda
            não passou por ele.
          </p>
        )
      )}
      {(elenco || temDesfalque) && (
        <section className="bt-jogo">
          <ElencoDoJogo
            casa={casa}
            fora={fora}
            nota=""
            escalacao={elenco}
            desfalques={j.desfalques}
          />
        </section>
      )}
      <TodosOsMercados j={j} vivo={vivo} />
    </>
  );
}

export function ModalDoJogo() {
  const [id, setId] = useState<number | null>(null);
  const dialogo = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const abrir = (e: Event) => setId((e as CustomEvent<number>).detail);
    window.addEventListener(EVENTO_ABRIR_JOGO, abrir);
    return () => window.removeEventListener(EVENTO_ABRIR_JOGO, abrir);
  }, []);

  useEffect(() => {
    const d = dialogo.current;
    if (!d) return;
    if (id !== null && !d.open) d.showModal();
    if (id === null && d.open) d.close();
  }, [id]);

  return (
    // biome-ignore lint/a11y/useKeyWithClickEvents: clicar fora da caixa e atalho do mouse; o dialog fecha com Esc sozinho.
    <dialog
      ref={dialogo}
      className="modal-jogo"
      onClose={() => setId(null)}
      onClick={e => {
        if (e.target === e.currentTarget) setId(null);
      }}
    >
      <div className="mj-caixa">
        <button type="button" className="mj-fechar" aria-label="Fechar" onClick={() => setId(null)}>
          ×
        </button>
        {id !== null && <Conteudo id={id} />}
      </div>
    </dialog>
  );
}
