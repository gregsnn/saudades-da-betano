// Aba Jogos: os proximos jogos, um card por jogo.

import { useDeferredValue, useMemo, useState } from "react";
import { useJogoInteiro, useJogos } from "../api/consultas";
import type { JogoDaLista } from "../api/tipos";
import { useAosPoucos } from "../componentes/AosPoucos";
import { Barreira } from "../componentes/Barreira";
import { Busca, Carregando, Escolha } from "../componentes/basicos";
import { EsqueletoDeJogos, EsqueletoDoCorpo } from "../componentes/Esqueletos";
import {
  ChipsDia,
  casaComBusca,
  doCampeonato,
  opcoesDeDia,
  opcoesDeLiga,
  passaNoDia,
} from "../componentes/filtros";
import { CardDoJogo } from "../componentes/jogo/CardDoJogo";
import { Corpo } from "../componentes/jogo/Corpo";
import jogoCss from "../componentes/jogo/Jogo.module.css";
import { irPara } from "../navegacao";
import basicosCss from "../ui/basicos.module.css";
import controlesCss from "../ui/controles.module.css";

const ORDENS: Record<string, (j: JogoDaLista) => number | string> = {
  // Confianca baixa desce na lista: o desvio existe, mas apoiado em pouco.
  leitura: j => -Math.abs(j.highlight?.delta ?? 0) * (j.confidence === "baixa" ? 0.5 : 1),
  data: j => j.utc_date,
  gols: j => -j.expected_total,
  over: j => -j.over_2_5,
  btts: j => -j.btts,
  under: j => -j.under_2_5,
};

const OPCOES_DE_ORDEM = [
  ["leitura", "Jogos que mais fogem do normal primeiro"],
  ["data", "Por horário do jogo"],
  ["gols", "Mais gols esperados primeiro"],
  ["over", "Maior chance de sair 3 gols ou mais"],
  ["btts", "Maior chance de os dois times marcarem"],
  ["under", "Maior chance de sair no máximo 2 gols"],
] as const;

// O card aberto: o jogo inteiro so vem entao (a lista traz o que o card
// fechado mostra); o esqueleto segura o lugar enquanto ele chega.
function CorpoDoJogo({ id }: { id: number }) {
  const { data: j, error } = useJogoInteiro(id);
  if (error)
    return (
      <div className={jogoCss.corpo}>
        <Carregando erro={error} />
      </div>
    );
  if (!j) return <EsqueletoDoCorpo />;
  return <Corpo j={j} />;
}

const corpoDoJogo = (id: number) => <CorpoDoJogo id={id} />;

export function TelaJogos({ campeonato }: { campeonato: string | null }) {
  const { data: jogos, error } = useJogos();
  const [dia, setDia] = useState<string | null>(null);
  const [ordem, setOrdem] = useState<string>("leitura");
  const [busca, setBusca] = useState("");
  // A lista segue a busca um instante depois: a letra aparece no campo na
  // hora, e o filtro dos jogos roda sem segurar a digitacao.
  const buscaDaLista = useDeferredValue(busca);

  // O campeonato vem do endereco (menu lateral). Os dias sao os dele: um
  // campeonato que so joga daqui a cinco dias abre no dia em que joga.
  const doEscolhido = useMemo(
    () => (jogos ?? []).filter(j => doCampeonato(j, campeonato)),
    [jogos, campeonato],
  );
  // Outro campeonato: o dia volta para o primeiro dele (no proprio desenho,
  // sem efeito - senao a tela desenha uma vez com o dia velho).
  const [doCampeonato_, setDoCampeonato] = useState(campeonato);
  if (doCampeonato_ !== campeonato) {
    setDoCampeonato(campeonato);
    setDia(null);
  }
  const dias = useMemo(() => opcoesDeDia(doEscolhido), [doEscolhido]);
  const ligas = useMemo(() => (jogos ? opcoesDeLiga(jogos) : []), [jogos]);
  const diaAtivo = dia ?? dias[0]?.[0] ?? "todos";

  const lista = useMemo(() => {
    const chave = ORDENS[ordem]!;
    return doEscolhido
      .filter(j => passaNoDia(j, diaAtivo) && casaComBusca(j, buscaDaLista))
      .sort((a, b) => (chave(a) > chave(b) ? 1 : -1));
  }, [doEscolhido, diaAtivo, buscaDaLista, ordem]);

  const { visiveis, fimDaLista } = useAosPoucos(
    lista,
    `${campeonato}|${diaAtivo}|${buscaDaLista}|${ordem}`,
  );

  if (!jogos) return <Carregando erro={error} esqueleto={<EsqueletoDeJogos />} />;

  return (
    <section>
      <div className={controlesCss.controls}>
        <ChipsDia opcoes={dias} atual={diaAtivo} aoTrocar={setDia} />
        <div className={controlesCss.barraFiltros}>
          <Busca valor={busca} aoTrocar={setBusca} />
          <Escolha
            valor={campeonato ?? "todas"}
            opcoes={ligas}
            aoTrocar={v => irPara("jogos", v === "todas" ? null : v)}
            rotulo="Campeonato"
          />
          <Escolha valor={ordem} opcoes={OPCOES_DE_ORDEM} aoTrocar={setOrdem} rotulo="Ordem" />
        </div>
      </div>
      {lista.length ? (
        <>
          <div className={jogoCss.grid}>
            {visiveis.map(j => (
              <Barreira key={j.fixture_id} tamanho="card" onde="card de jogo">
                <CardDoJogo j={j} corpo={corpoDoJogo} />
              </Barreira>
            ))}
          </div>
          {fimDaLista}
        </>
      ) : (
        <div className={basicosCss.empty}>
          {jogos.length
            ? "Nenhum jogo nesse dia. Tente outro filtro."
            : "Nenhum jogo marcado para os próximos dias."}
        </div>
      )}
    </section>
  );
}
