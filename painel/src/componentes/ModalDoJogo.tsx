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
import { type KeyboardEvent, useEffect, useRef, useState } from "react";
import { useJogo } from "../api/consultas";
import type {
  AoVivo, EstatisticasAoVivo, JogoAoVivo, JogoDetalhado, Lance, MercadoDoJogo,
} from "../api/tipos";
import { umaParte } from "../util/conferir";
import { num, pct, quando } from "../util/numeros";
import { passo } from "../util/passos";
import { Brasao } from "./CartaoDoBilhete";
import { ElencoDoJogo } from "./Elenco";
import { EsqueletoDeTabela } from "./Esqueletos";
import { Estatisticas, LinhaDoTempo } from "./LancesAoVivo";

const EVENTO = "abrir-jogo";

// Os gols esperados e medias do modal, com duas casas.
const num2 = (v: number) => num(v, 2);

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
  bateu: "✓", caiu: "✗", batendo: "•", faltando: "•", esperando: "…",
};

function Placar({ j, vivo }: { j: JogoDetalhado; vivo?: JogoAoVivo }) {
  const casa = j.casa ?? "Mandante";
  const fora = j.fora ?? "Visitante";
  const placar = j.placar ?? (vivo && vivo.fase !== "antes" ? vivo.placar : null);
  const [escudoCasa, escudoFora] = (j.escudos?.some(Boolean) ? j.escudos : vivo?.escudos) ?? [null, null];
  const [lc, lf] = j.gols_esperados;
  const saiu = !placar ? null
    : placar[0] > placar[1] ? "casa" : placar[0] === placar[1] ? "empate" : "fora";
  const opcoes = [
    ["casa", casa, j.chances.casa], ["empate", "Empate", j.chances.empate],
    ["fora", fora, j.chances.fora],
  ] as const;
  return (
    <section className="bt-jogo">
      <div className="bt-confronto">
        <span className="bt-times mj2-times">
          <span><Brasao url={escudoCasa} nome={casa} />{casa}</span>
          <span><Brasao url={escudoFora} nome={fora} />{fora}</span>
        </span>
        {placar && <span className="bt-gols mj2-gols"><b>{placar[0]}</b><b>{placar[1]}</b></span>}
      </div>
      <div className="mj2-previsto">
        {lc != null && lf != null && (
          <span>O modelo esperava <b>{num2(lc + lf)}</b> gols ({num2(lc)} × {num2(lf)})</span>
        )}
        <div className="mj-1x2">
          {opcoes.map(([chave, nome, p]) => (
            <span key={chave} className={saiu === chave ? "saiu" : ""}>
              {nome} <b>{p == null ? "–" : pct(p)}</b>
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}

function PassoDoMercado({ m, j, vivo }: { m: MercadoDoJogo; j: JogoDetalhado; vivo?: JogoAoVivo }) {
  const p = passo(m.chave, j.casa ?? "Mandante", j.fora ?? "Visitante");
  const estado = estadoDo(m, vivo);
  return (
    <li className={`bt-passo ${estado}`}>
      <span className="bt-ponto" aria-label={estado} />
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
function Destaques({ j, vivo }: { j: JogoDetalhado; vivo?: JogoAoVivo }) {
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
        <span>Os mais prováveis<i>chance de antes do jogo</i></span>
        {decididos > 0 && <b>{bateram} de {decididos} bateram</b>}
      </div>
      <ol className="bt-passos">
        {lista.map(m => <PassoDoMercado key={m.chave} m={m} j={j} vivo={vivo} />)}
      </ol>
    </section>
  );
}

// Todos os mercados, recolhidos: por familia ("Total de gols", "Escanteios"...),
// cada linha com a chance e o que aconteceu.
function TodosOsMercados({ j, vivo }: { j: JogoDetalhado; vivo?: JogoAoVivo }) {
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
                    <i aria-label={estado}>{MARCA[estado]}</i>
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
  if (error || !j) return <p className="mj-aviso">Não deu para abrir este jogo: {String(error?.message ?? "")}</p>;
  const casa = j.casa ?? "Mandante";
  const fora = j.fora ?? "Visitante";
  const estatisticas = comCartoesDosLances(j) ?? vivo?.estatisticas;
  const lances = j.lances?.length ? j.lances : vivo?.lances;
  const elenco = j.escalacao ?? j.escalacao_prevista;
  const temDesfalque = !!j.desfalques && j.desfalques.casa.length + j.desfalques.fora.length > 0;
  return (
    <>
      <header className="bt-topo mj2-topo">
        <span className="bt-bola" aria-hidden="true">⚽</span>
        <b className="bt-nome">{j.liga}</b>
        <span className="mj2-quando">{quando(j.data)}{j.arbitro && ` · Árbitro: ${j.arbitro}`}</span>
      </header>
      <Placar j={j} vivo={vivo} />
      <Destaques j={j} vivo={vivo} />
      {estatisticas && <section className="bt-jogo"><Estatisticas e={estatisticas} /></section>}
      {lances?.length ? (
        <section className="bt-jogo">
          <div className="av2-titulo">Lances</div>
          <LinhaDoTempo lances={lances} />
        </section>
      ) : !estatisticas && (
        <p className="bt-jogo mj-aviso">Sem lances e números deste jogo: a liga não tem a página no FotMob, ou o pipeline ainda não passou por ele.</p>
      )}
      {(elenco || temDesfalque) && (
        <section className="bt-jogo">
          <ElencoDoJogo casa={casa} fora={fora} nota="" escalacao={elenco} desfalques={j.desfalques} />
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
