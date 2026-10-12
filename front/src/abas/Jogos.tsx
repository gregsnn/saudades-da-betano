// Aba Jogos: os proximos jogos em lista, por campeonato, com o jogo escolhido
// aberto num painel ao lado (no celular, por cima da lista).

import { useDeferredValue, useMemo, useState } from "react";
import { useJogoInteiro, useJogos } from "../api/consultas";
import type { JogoDaLista } from "../api/tipos";
import { useAosPoucos } from "../componentes/AosPoucos";
import { Busca, Carregando, Escolha } from "../componentes/basicos";
import { EsqueletoDeJogos } from "../componentes/Esqueletos";
import {
  ChipsDia,
  casaComBusca,
  doCampeonato,
  opcoesDeDia,
  passaNoDia,
} from "../componentes/filtros";
import css from "../componentes/jogo/Lista.module.css";
import { ListaDeJogos } from "../componentes/jogo/ListaDeJogos";
import { PainelDoJogo } from "../componentes/jogo/PainelDoJogo";
import { useEscolhido } from "../componentes/useEscolhido";
import basicosCss from "../ui/basicos.module.css";
import { cx } from "../ui/cx";
import { nomeCurto, REGIOES, regiao } from "../util/ligas";
import { normalizar } from "../util/numeros";

// Por campeonato: as regioes na ordem de sempre (Brasil primeiro), os
// campeonatos por nome e, dentro de cada um, por horario.
const chaveDoCampeonato = (j: JogoDaLista) =>
  `${String(REGIOES.indexOf(regiao(j.league))).padStart(2, "0")}|${normalizar(
    nomeCurto(j.league, j.league_curto),
  )}|${j.utc_date}`;

const ORDENS: Record<string, (j: JogoDaLista) => number | string> = {
  campeonato: chaveDoCampeonato,
  // Confianca baixa desce na lista: o desvio existe, mas apoiado em pouco.
  leitura: j => -Math.abs(j.highlight?.delta ?? 0) * (j.confidence === "baixa" ? 0.5 : 1),
  data: j => j.utc_date,
  gols: j => -j.expected_total,
  over: j => -j.over_2_5,
  btts: j => -j.btts,
  under: j => -j.under_2_5,
};

const OPCOES_DE_ORDEM = [
  ["campeonato", "Por campeonato"],
  ["leitura", "Jogos que mais fogem do normal primeiro"],
  ["data", "Por horário do jogo"],
  ["gols", "Mais gols esperados primeiro"],
  ["over", "Maior chance de sair 3 gols ou mais"],
  ["btts", "Maior chance de os dois times marcarem"],
  ["under", "Maior chance de sair no máximo 2 gols"],
] as const;

export function TelaJogos({ campeonato }: { campeonato: string | null }) {
  const { data: jogos, error } = useJogos();
  const [dia, setDia] = useState<string | null>(null);
  const [ordem, setOrdem] = useState<string>("campeonato");
  const [busca, setBusca] = useState("");
  // A lista segue a busca um instante depois: a letra aparece no campo na
  // hora, e o filtro dos jogos roda sem segurar a digitacao.
  const buscaDaLista = useDeferredValue(busca);

  // O campeonato vem do endereco (seletor do cabecalho). Os dias sao os dele:
  // um campeonato que so joga daqui a cinco dias abre no dia em que joga.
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
    60,
  );

  const { ativo, emTelaCheia, escolher, fechar } = useEscolhido(lista, j => j.fixture_id);
  const detalhe = useJogoInteiro(ativo?.fixture_id ?? null);

  if (!jogos) return <Carregando erro={error} esqueleto={<EsqueletoDeJogos />} />;

  return (
    <section className={css.tela}>
      <section className={css.filtros} aria-label="Filtros">
        <ChipsDia opcoes={dias} atual={diaAtivo} aoTrocar={setDia} classe={css.chipsDia} />
        <Busca valor={busca} aoTrocar={setBusca} />
        <Escolha valor={ordem} opcoes={OPCOES_DE_ORDEM} aoTrocar={setOrdem} rotulo="Ordem" />
        <p className={css.total}>
          {lista.length} {lista.length === 1 ? "jogo" : "jogos"}
        </p>
      </section>
      {lista.length ? (
        <>
          <ListaDeJogos
            jogos={visiveis}
            agrupar={ordem === "campeonato"}
            escolhido={ativo?.fixture_id ?? null}
            aoEscolher={escolher}
            rodape={fimDaLista}
          />
          <section
            aria-label="Detalhes do jogo"
            // biome-ignore lint/a11y/noNoninteractiveTabindex: regiao rolavel, o teclado precisa chegar nela
            tabIndex={0}
            className={cx(css.painelCol, emTelaCheia ? css.aberto : undefined)}
          >
            {ativo && (
              <PainelDoJogo
                key={ativo.fixture_id}
                j={ativo}
                inteiro={detalhe.data}
                erro={detalhe.error}
                aoFechar={fechar}
              />
            )}
          </section>
        </>
      ) : (
        <div className={basicosCss.empty} style={{ gridArea: "lista" }}>
          {jogos.length
            ? "Nenhum jogo nesse dia. Tente outro filtro."
            : "Nenhum jogo marcado para os próximos dias."}
        </div>
      )}
    </section>
  );
}
