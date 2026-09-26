// Aba Destaques: o que cada jogo tem de mais provavel, agrupado por jogo.
//
// Era a aba Entradas do painel antigo, da epoca das apostas. Sai tudo que
// era preco (odd minima, "casa paga", lucro): apostar nao e o uso do projeto
// desde 25/09/2026. Fica o que e leitura de jogo - a chance, o normal do
// campeonato, quanto este jogo foge dele, a faixa - e entra no topo quanto
// os destaques ja conferidos bateram, faixa por faixa.

import { useEffect, useMemo, useState, type ReactNode } from "react";
import { useDestaques, useJogos } from "../api/consultas";
import type { FaixaDeAcerto, ItemDestaque, Jogo } from "../api/tipos";
import { Aviso, Busca, Carregando, Escolha } from "../componentes/basicos";
import {
  casaComBusca, ChipsDia, doCampeonato, opcoesDeDia, opcoesDeLiga, passaNoDia,
} from "../componentes/filtros";
import { irPara } from "../navegacao";
import { pct, quando, sinal } from "../util/numeros";

// O rotulo concorda com a palavra: "historico forte", nao "historico alta".
const FORCA = { alta: "forte", media: "médio", baixa: "fraco" } as const;

const FAMILIAS = [
  "Resultado Final", "Chance Dupla", "Total de Gols", "Quem marca",
  "Total de Gols - 1º Tempo", "Total de Gols - 2º Tempo", "Combinadas",
];

const OPCOES_DE_DESVIO = [
  ["0.08", "Só o que é bem mais provável aqui (8+ pontos)"],
  ["0.15", "Muito mais provável aqui (15+ pontos)"],
  ["0.04", "Um pouco mais provável (4+ pontos)"],
  ["0", "Tudo que não é abaixo do normal"],
  ["-1", "Tudo, inclusive o que é menos provável aqui"],
] as const;
const OPCOES_DE_ORDEM = [
  ["data", "Ordenar por horário do jogo"],
  ["destaque", "Jogos mais fora do normal primeiro"],
  ["quantidade", "Jogos com mais destaques primeiro"],
] as const;
const OPCOES_DE_FAMILIA: [string, string][] = [
  ["todas", "Todos os tipos de mercado"],
  ...FAMILIAS.map((f): [string, string] => [f,
    f === "Quem marca" ? "Quem marca e quem não leva gol"
      : f === "Combinadas" ? "Duas coisas ao mesmo tempo" : f]),
];
const OPCOES_DE_MINIMO = [
  ["0.70", "O que tem 70% de chance ou mais"],
  ["0.80", "Só o que tem 80% ou mais"],
  ["0.90", "Só o que tem 90% ou mais"],
] as const;
const OPCOES_DE_CONFIANCA = [
  ["todas", "Com ou sem histórico suficiente"],
  ["alta", "Só jogos com bastante histórico"],
  ["nao-baixa", "Esconder os de histórico fraco"],
] as const;

// Quanto os destaques ja conferidos bateram: a resposta honesta para "da
// para confiar num 85%?".
function AcertoPorFaixa({ faixas }: { faixas: FaixaDeAcerto[] }) {
  if (!faixas.length) {
    return <Aviso>Nenhum destaque foi conferido ainda: a conta de quanto eles
      bateram começa depois da primeira rodada.</Aviso>;
  }
  return (
    <Aviso>
      <b>Quanto os destaques já conferidos bateram.</b> Se o modelo está bem
      calibrado, cada faixa bate perto do que prometeu — nem muito acima, nem
      muito abaixo.
      <div className="numeros">
        {faixas.map(f => {
          const diferenca = Math.round((f.bateu - f.previsto) * 100);
          const classe = Math.abs(diferenca) < 3 ? "igual" : diferenca > 0 ? "acima" : "abaixo";
          return (
            <div key={f.faixa} className="numero">
              <span>{f.faixa} · {f.entradas} conferidos</span>
              <b>{pct(f.bateu)}</b>
              <span className={`contra ${classe}`}>prometido {pct(f.previsto)}</span>
            </div>
          );
        })}
      </div>
      Com poucos conferidos numa faixa, a diferença ainda é mais sorte que sinal.
    </Aviso>
  );
}

// Tudo que nao e a chance, numa frase: o normal do campeonato, quanto este
// jogo foge dele e a faixa de incerteza.
function LinhaSecundaria({ e }: { e: ItemDestaque }) {
  const pontos = Math.round((e.delta ?? 0) * 100);
  const partes: ReactNode[] = [];
  if (e.base != null) partes.push(`normal do campeonato ${pct(e.base)}`);
  if (Math.abs(pontos) >= 3) {
    partes.push(<span className={pontos > 0 ? "up" : "down"}>{sinal(pontos)} pontos</span>);
  }
  if (e.lo != null && e.hi != null) {
    partes.push(`faixa ${Math.round(e.lo * 100)}–${Math.round(e.hi * 100)}%`);
  }
  return (
    <span className="linha-secundaria">
      {partes.map((p, i) => <span key={i}>{i ? " · " : ""}{p}</span>)}
    </span>
  );
}

function Grupos({ lista }: { lista: ItemDestaque[] }) {
  const porFamilia = new Map<string, ItemDestaque[]>();
  for (const e of lista) porFamilia.set(e.familia, [...(porFamilia.get(e.familia) ?? []), e]);
  const nomes = [...porFamilia.keys()].sort((a, b) => FAMILIAS.indexOf(a) - FAMILIAS.indexOf(b));
  return (
    <>
      {nomes.map(nome => (
        <div key={nome} className="familia-grupo">
          <div className="familia-titulo">{nome}</div>
          {porFamilia.get(nome)!.map(e => (
            <div key={e.chave} className="linha-mercado">
              <div className="linha-texto">
                <span className="linha-nome">{e.mercado}</span>
                <LinhaSecundaria e={e} />
              </div>
              <div className={`linha-chance ${e.prob >= 0.85 ? "p-alta" : "p-media"}`}>{pct(e.prob)}</div>
            </div>
          ))}
        </div>
      ))}
    </>
  );
}

function Bloco({ j, lista }: { j: Jogo; lista: ItemDestaque[] }) {
  const melhor = lista.reduce((a, b) => (Math.abs(b.delta ?? 0) > Math.abs(a.delta ?? 0) ? b : a));
  const pontos = Math.round((melhor.delta ?? 0) * 100);
  return (
    <details className="bloco" open>
      <summary>
        <div className="bloco-topo">
          <span className="bloco-quando">{quando(j.utc_date)}</span>
          <span className="bloco-liga">{j.league_nome}</span>
          <span className="bloco-jogo">{j.home_short} x {j.away_short}</span>
          <span className="bloco-xg"><b>{j.expected_total.toFixed(2)}</b> gols esperados</span>
          <span className="bloco-resumo">
            <b>{lista.length}</b> {lista.length === 1 ? "destaque" : "destaques"} ·{" "}
            {Math.abs(pontos) >= 3
              ? <>mais fora do normal: <span className="destaque">{melhor.mercado} ({sinal(pontos)} pontos)</span></>
              : <span>nada foge do normal do campeonato</span>}
            {" "}· <span className={`pill ${j.confidence}`}>histórico {FORCA[j.confidence]}</span>
          </span>
        </div>
      </summary>
      <div className="mercados"><Grupos lista={lista} /></div>
    </details>
  );
}

export function TelaDestaques({ campeonato }: { campeonato: string | null }) {
  const { data: jogos, error: erroJogos } = useJogos();
  const { data: dados, error } = useDestaques();
  const [dia, setDia] = useState<string | null>(null);
  const [busca, setBusca] = useState("");
  const [desvio, setDesvio] = useState<string>("0.08");
  const [ordem, setOrdem] = useState<string>("data");
  const [familia, setFamilia] = useState("todas");
  const [minimo, setMinimo] = useState<string>("0.70");
  const [confianca, setConfianca] = useState<string>("todas");

  // Cada destaque traz so o id do jogo; horario, campeonato e confianca vem
  // do jogo, sem repetir os mesmos campos em milhares de linhas.
  const porId = useMemo(() => new Map((jogos ?? []).map(j => [j.fixture_id, j])), [jogos]);
  const doEscolhido = useMemo(
    () => (jogos ?? []).filter(j => doCampeonato(j, campeonato)), [jogos, campeonato],
  );
  useEffect(() => { setDia(null); }, [campeonato]);
  const dias = useMemo(() => opcoesDeDia(doEscolhido), [doEscolhido]);
  const ligas = useMemo(() => (jogos ? opcoesDeLiga(jogos) : []), [jogos]);
  const diaAtivo = dia ?? dias[0]?.[0] ?? "todos";

  const blocos = useMemo(() => {
    if (!jogos || !dados) return [];
    const corte = parseFloat(desvio);
    const chanceMinima = parseFloat(minimo);
    const porJogo = new Map<number, ItemDestaque[]>();
    for (const e of dados.destaques) {
      const j = porId.get(e.fixture_id);
      if (!j) continue;
      // Desvio negativo e "menos provavel aqui do que num jogo qualquer do
      // campeonato": no historico, esses entregaram 2,5 pontos abaixo do que
      // prometiam. Por isso a lista abre so com o que e mais provavel.
      if (corte >= 0 && (e.delta ?? 0) < corte) continue;
      const passa = e.prob >= chanceMinima
        && passaNoDia(j, diaAtivo)
        && doCampeonato(j, campeonato)
        && (familia === "todas" || e.familia === familia)
        && (confianca === "todas"
          || (confianca === "alta" && j.confidence === "alta")
          || (confianca === "nao-baixa" && j.confidence !== "baixa"))
        && casaComBusca(j, busca);
      if (passa) porJogo.set(e.fixture_id, [...(porJogo.get(e.fixture_id) ?? []), e]);
    }
    const maiorDesvio = (l: ItemDestaque[]) => Math.max(...l.map(e => Math.abs(e.delta ?? 0)));
    const chave: (l: ItemDestaque[]) => number | string = {
      data: (l: ItemDestaque[]) => porId.get(l[0]!.fixture_id)!.utc_date,
      destaque: (l: ItemDestaque[]) => -maiorDesvio(l),
      quantidade: (l: ItemDestaque[]) => -l.length,
    }[ordem as "data"];
    return [...porJogo.values()]
      .map(l => l.sort((a, b) => b.prob - a.prob))
      .sort((a, b) => (chave(a) > chave(b) ? 1 : chave(a) < chave(b) ? -1 : 0));
  }, [jogos, dados, porId, desvio, minimo, diaAtivo, campeonato, familia, confianca, busca, ordem]);

  if (!jogos || !dados) return <Carregando erro={erroJogos ?? error} />;
  const semDestaque = doEscolhido.filter(j => passaNoDia(j, diaAtivo)).length - blocos.length;

  return (
    <section>
      <AcertoPorFaixa faixas={dados.acerto?.faixas ?? []} />
      <div className="controls">
        <ChipsDia opcoes={dias} atual={diaAtivo} aoTrocar={setDia} />
        <div className="barra-filtros">
          <Busca valor={busca} aoTrocar={setBusca} />
          <Escolha valor={campeonato ?? "todas"} opcoes={ligas}
            aoTrocar={v => irPara("destaques", v === "todas" ? null : v)} />
          <Escolha valor={desvio} opcoes={OPCOES_DE_DESVIO} aoTrocar={setDesvio} />
          <Escolha valor={ordem} opcoes={OPCOES_DE_ORDEM} aoTrocar={setOrdem} />
          <details className="mais-filtros">
            <summary>Mais filtros</summary>
            <div className="selects">
              <Escolha valor={familia} opcoes={OPCOES_DE_FAMILIA} aoTrocar={setFamilia} />
              <Escolha valor={minimo} opcoes={OPCOES_DE_MINIMO} aoTrocar={setMinimo} />
              <Escolha valor={confianca} opcoes={OPCOES_DE_CONFIANCA} aoTrocar={setConfianca} />
            </div>
          </details>
        </div>
      </div>
      {blocos.length
        ? <div className="wrap">{blocos.map(l => (
            <Bloco key={l[0]!.fixture_id} j={porId.get(l[0]!.fixture_id)!} lista={l} />
          ))}</div>
        : <div className="empty">Nada encontrado com esses filtros. Tente baixar a
            chance mínima ou aceitar desvios menores.</div>}
      {semDestaque > 0 && (
        <div className="sem-entrada">Outros {semDestaque}{" "}
          {semDestaque === 1 ? "jogo não tem" : "jogos não têm"} nada que passe desses filtros.</div>
      )}
    </section>
  );
}
