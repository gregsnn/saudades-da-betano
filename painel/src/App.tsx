// A casca do painel: o cabecalho, as abas e qual aba esta aberta.
//
// A aba aberta fica no endereco (#revisao): recarregar a pagina ou mandar o
// link abre na mesma aba.

import { useEffect, useState } from "react";
import { useAoVivo, useMeta } from "./api/consultas";
import { TelaAoVivo, temJogoRolando } from "./abas/AoVivo";
import { TelaDesempenho } from "./abas/Desempenho";
import { TelaDestaques } from "./abas/Destaques";
import { TelaJogos } from "./abas/Jogos";
import { TelaResultados } from "./abas/Resultados";
import { TelaRevisao } from "./abas/Revisao";

const ABAS = [
  { id: "jogos", nome: "Jogos" },
  { id: "destaques", nome: "Destaques" },
  { id: "ao-vivo", nome: "Ao vivo" },
  { id: "resultados", nome: "Já aconteceram" },
  { id: "revisao", nome: "Revisão" },
  { id: "desempenho", nome: "Desempenho" },
] as const;

type IdDaAba = (typeof ABAS)[number]["id"];

function abaDoEndereco(): IdDaAba {
  const id = location.hash.slice(1);
  return ABAS.find(a => a.id === id)?.id ?? "jogos";
}

function Subtitulo() {
  const { data: meta } = useMeta();
  if (!meta) return <div className="sub">&nbsp;</div>;
  const quando = new Date(meta.atualizado_em).toLocaleString("pt-BR", {
    day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit",
  });
  const fora = meta.ignorados
    ? ` ${meta.ignorados} ${meta.ignorados === 1 ? "jogo ficou" : "jogos ficaram"} de fora`
      + " por falta de histórico do campeonato."
    : "";
  return (
    <div className="sub">
      {meta.jogos} jogos nos próximos dias, em {meta.ligas} campeonatos.
      Atualizado em {quando}.{fora}
    </div>
  );
}

export function App() {
  const [atual, setAtual] = useState<IdDaAba>(abaDoEndereco);
  useEffect(() => {
    const aoMudar = () => setAtual(abaDoEndereco());
    addEventListener("hashchange", aoMudar);
    return () => removeEventListener("hashchange", aoMudar);
  }, []);

  // O ao vivo e lido aqui, e nao na aba: o ponto vermelho na aba avisa que
  // tem jogo rolando mesmo com outra aba aberta.
  const aoVivo = useAoVivo();
  const rolando = temJogoRolando(aoVivo.data);

  return (
    <>
      <header>
        <h1>Chance de gol nos próximos jogos<span className="ponto">.</span></h1>
        <Subtitulo />
        <nav className="nav">
          {ABAS.map(a => (
            <button key={a.id} className={a.id === atual ? "atual" : ""}
              onClick={() => { location.hash = a.id; }}>
              {a.nome}
              {a.id === "ao-vivo" && rolando && <span className="vivo-ponto" />}
            </button>
          ))}
        </nav>
      </header>
      {atual === "jogos" && <TelaJogos />}
      {atual === "destaques" && <TelaDestaques />}
      {atual === "ao-vivo" && <TelaAoVivo dados={aoVivo.data} erro={aoVivo.error} />}
      {atual === "resultados" && <TelaResultados />}
      {atual === "revisao" && <TelaRevisao />}
      {atual === "desempenho" && <TelaDesempenho />}
    </>
  );
}
