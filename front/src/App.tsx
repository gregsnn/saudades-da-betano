// A casca do painel: o menu lateral em arvore, o cabecalho e a aba aberta.
//
// Onde a pessoa esta (aba e campeonato) mora no endereco - navegacao.ts:
// recarregar a pagina ou mandar o link abre no mesmo lugar.

import { lazy, memo, type ReactNode, Suspense, useEffect, useState } from "react";
import { useAoVivo, useMeta } from "./api/consultas";
import css from "./casca/Casca.module.css";
import { Conexao } from "./casca/Conexao";
import { Menu, useCampeonatos } from "./casca/Menu";
import { ModalDoJogo } from "./casca/ModalDoJogo";
import { Barreira } from "./componentes/Barreira";
import {
  EsqueletoAoVivo,
  EsqueletoDeBilhetes,
  EsqueletoDeJogos,
  EsqueletoDeTabela,
} from "./componentes/Esqueletos";
import { ABAS, endereco, useRota } from "./navegacao";
import { cx } from "./ui/cx";

function Subtitulo() {
  const { data: meta } = useMeta();
  if (!meta) return <div className={css.sub}>&nbsp;</div>;
  const quando = new Date(meta.atualizado_em).toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
  const fora = meta.ignorados
    ? ` ${meta.ignorados} ${meta.ignorados === 1 ? "jogo ficou" : "jogos ficaram"} de fora` +
      " por falta de histórico do campeonato."
    : "";
  return (
    <div className={css.sub}>
      {meta.jogos} jogos nos próximos dias, em {meta.ligas} campeonatos. Atualizado em {quando}.
      {fora}
    </div>
  );
}

// Cada aba e baixada so quando e aberta (30/09/2026): a primeira visita no
// celular baixava o codigo das seis, e ~190 KB dele nao eram usados na aba
// aberta. Enquanto o codigo dela chega, o esqueleto de sempre.
//
// E as que nao dependem do ao vivo, memorizadas: o App e redesenhado a cada
// leitura do ao vivo (30 s, por causa do ponto vermelho no menu), e sem isto
// a aba aberta inteira era redesenhada junto, sem nada ter mudado nela.
const Jogos = memo(lazy(() => import("./abas/Jogos").then(m => ({ default: m.TelaJogos }))));
const Resultados = memo(
  lazy(() => import("./abas/Resultados").then(m => ({ default: m.TelaResultados }))),
);
const Revisao = memo(lazy(() => import("./abas/Revisao").then(m => ({ default: m.TelaRevisao }))));
const Desempenho = memo(
  lazy(() => import("./abas/Desempenho").then(m => ({ default: m.TelaDesempenho }))),
);
const Bilhetes = memo(
  lazy(() => import("./abas/Bilhetes").then(m => ({ default: m.TelaBilhetes }))),
);
const TelaAoVivo = lazy(() => import("./abas/AoVivo").then(m => ({ default: m.TelaAoVivo })));

const ESPERANDO_A_ABA: Record<string, ReactNode> = {
  jogos: <EsqueletoDeJogos />,
  "ao-vivo": <EsqueletoAoVivo />,
  bilhetes: <EsqueletoDeBilhetes />,
};

// As abas de cards, que ocupam a tela larga (app.css, .conteudo.larga).
const ABAS_LARGAS = new Set<string>(["ao-vivo", "bilhetes"]);

export function App() {
  const rota = useRota();
  const [gaveta, setGaveta] = useState(false);
  // O ao vivo e lido aqui, e nao na aba: o menu acende o ponto vermelho no
  // campeonato que tem jogo rolando, com qualquer aba aberta.
  const aoVivo = useAoVivo(rota.aba === "ao-vivo");
  const { nomes } = useCampeonatos(aoVivo.data);
  const aba = ABAS.find(a => a.id === rota.aba)!;
  const campeonato = rota.campeonato;
  const nomeDoCampeonato = campeonato ? (nomes.get(campeonato) ?? campeonato) : null;

  // Gaveta aberta no celular: Esc fecha, e a pagina nao rola por baixo.
  useEffect(() => {
    if (!gaveta) return;
    const aoTeclar = (e: KeyboardEvent) => {
      if (e.key === "Escape") setGaveta(false);
    };
    addEventListener("keydown", aoTeclar);
    document.body.classList.add("gaveta-aberta");
    return () => {
      removeEventListener("keydown", aoTeclar);
      document.body.classList.remove("gaveta-aberta");
    };
  }, [gaveta]);

  // Trocou de aba ou campeonato: volta para o topo.
  // biome-ignore lint/correctness/useExhaustiveDependencies: a aba e o campeonato sao o gatilho, nao entram no corpo.
  useEffect(() => {
    scrollTo({ top: 0 });
  }, [rota.aba, rota.campeonato]);

  return (
    <div className={css.casca}>
      <aside className={cx(css.lateral, gaveta ? css.aberta : undefined)}>
        <a className={css.lateralMarca} href={endereco("jogos")} onClick={() => setGaveta(false)}>
          Futebol Gols<span className={css.ponto}>.</span>
        </a>
        <Barreira onde="menu" recomeco={rota.aba}>
          <Menu rota={rota} aoVivo={aoVivo.data} aoEscolher={() => setGaveta(false)} />
        </Barreira>
      </aside>
      {gaveta && (
        // biome-ignore lint/a11y/noStaticElementInteractions: o fundo e atalho do mouse; o teclado fecha com Esc.
        // biome-ignore lint/a11y/useKeyWithClickEvents: idem.
        <div className={css.lateralFundo} onClick={() => setGaveta(false)} />
      )}

      <main className={cx(css.conteudo, ABAS_LARGAS.has(rota.aba) ? css.larga : undefined)}>
        <header>
          <button
            type="button"
            className={css.abrirMenu}
            aria-label="Abrir o menu"
            aria-expanded={gaveta}
            onClick={() => setGaveta(true)}
          >
            <span aria-hidden="true">☰</span> Menu
          </button>
          <h1>
            Chance de gol nos próximos jogos<span className={css.ponto}>.</span>
          </h1>
          <Subtitulo />
          <Conexao />
          <div className={css.trilha}>
            <a href={endereco(aba.id)}>{aba.nome}</a>
            {nomeDoCampeonato && (
              <>
                {" "}
                <span aria-hidden="true">›</span> <b>{nomeDoCampeonato}</b>
              </>
            )}
          </div>
        </header>
        <Barreira onde={`aba ${rota.aba}`} recomeco={`${rota.aba}|${campeonato}`}>
          <Suspense fallback={ESPERANDO_A_ABA[rota.aba] ?? <EsqueletoDeTabela />}>
            {rota.aba === "jogos" && <Jogos campeonato={campeonato} />}
            {rota.aba === "ao-vivo" && (
              <TelaAoVivo dados={aoVivo.data} erro={aoVivo.error} campeonato={campeonato} />
            )}
            {rota.aba === "resultados" && <Resultados campeonato={campeonato} />}
            {rota.aba === "revisao" && <Revisao campeonato={campeonato} />}
            {rota.aba === "desempenho" && <Desempenho />}
            {rota.aba === "bilhetes" && <Bilhetes />}
          </Suspense>
        </Barreira>
        <Barreira onde="modal do jogo">
          <ModalDoJogo />
        </Barreira>
      </main>
    </div>
  );
}
