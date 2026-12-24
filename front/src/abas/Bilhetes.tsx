// Aba Bilhetes: simples e multiplas montadas com as chances do modelo, sem
// dinheiro - um jogo de pontos que testa as chances (modelo/bilhetes.py).
// Bilhete que bate devolve valor/chance; com as chances certas, cada um
// devolve em media o que foi colocado. Os do dia saem sozinhos do pipeline
// (modelo/bilhetes_automaticos), uma estrategia por bilhete.
//
// A aba so monta as pecas (componentes/bilhetes/); o que cada bilhete e -
// selo, resultado, fase - vem pronto do servidor, e util/bilhetes.ts so
// escolhe, ordena e conta.
//
// Tres vistas: "Do dia" (o prometido, o placar do dia e os bilhetes numa lista,
// com o escolhido aberto num painel ao lado - o mesmo desenho de Jogos),
// "Montar o meu" (MontarBilhete.tsx) e "Análise" (como o modelo foi:
// calibracao, estrategias, familias).

import { useMemo, useState } from "react";
import { useAoVivo, useApagarBilhete, useBilhetes, useCotacao, useJogos } from "../api/consultas";
import { Carregando } from "../componentes/basicos";
import bilhetesCss from "../componentes/bilhetes/bilhetes.module.css";
import {
  CartaoDoBilhete,
  type JogosAoVivo,
  type JogosPrevistos,
} from "../componentes/bilhetes/CartaoDoBilhete";
import { CotacaoDaCasa } from "../componentes/bilhetes/CotacaoDaCasa";
import { ErrarOEsperado } from "../componentes/bilhetes/ErrarOEsperado";
import { Filtros } from "../componentes/bilhetes/Filtros";
import { LinhaDoBilhete } from "../componentes/bilhetes/LinhaDoBilhete";
import { ApagarBilhete } from "../componentes/bilhetes/Montar";
import { ContraAOddFinal, OddFinalDoBilhete } from "../componentes/bilhetes/OddFinal";
import { Falhas, Placar } from "../componentes/bilhetes/Placar";
import { Prometido } from "../componentes/bilhetes/Prometido";
import { ResumoDoDia } from "../componentes/bilhetes/ResumoDoDia";
import { RolandoAgora } from "../componentes/bilhetes/RolandoAgora";
import { Estrategias, Familias } from "../componentes/bilhetes/Tabelas";
import { EsqueletoDeBilhetes } from "../componentes/Esqueletos";
import { ChipsDia } from "../componentes/filtros";
import listaCss from "../componentes/jogo/Lista.module.css";
import { Lista } from "../componentes/Lista";
import { Mosaico } from "../componentes/Mosaico";
import { useEscolhido } from "../componentes/useEscolhido";
import { useGuardado } from "../componentes/useGuardado";
import basicosCss from "../ui/basicos.module.css";
import controlesCss from "../ui/controles.module.css";
import { cx } from "../ui/cx";
import {
  diaDeAbertura,
  diaEmBrasilia,
  type EstadosAoVivo,
  estadoDe,
  type FaseDoBilhete,
  type Filtro,
  ordemDaSecao,
  passaNoFiltro,
  resumoDoDia,
} from "../util/bilhetes";
import { lerCotacao } from "../util/numeros";
import { MontarBilhete } from "./MontarBilhete";

// As secoes da lista, como as da aba Ao vivo. Os encerrados logo depois dos
// que estao rolando: o bilhete que acabou de fechar fica a vista.
const SECOES: [FaseDoBilhete, string][] = [
  ["rolando", "Em andamento"],
  ["decidido", "Encerrados"],
  ["esperando", "Ainda não começaram"],
];

type Vista = "dia" | "montar" | "analise";

const TODOS: Omit<Filtro, "dia"> = { forma: "todas", nivel: "todos", resultado: "todos" };

// O bilhete do dono sai enquanto nenhum jogo dele comecou.
function Apagar({ id }: { id: string }) {
  const { mutate, isPending, error } = useApagarBilhete();
  return <ApagarBilhete apagando={isPending} erro={error?.message} aoApagar={() => mutate(id)} />;
}

// O bilhete aberto contra a cotacao digitada: a conta e do servidor.
function ContraACasa({
  id,
  texto,
  aoMudar,
}: {
  id: string;
  texto: string;
  aoMudar: (texto: string) => void;
}) {
  const cotacao = lerCotacao(texto);
  const { data, isError } = useCotacao(id, cotacao);
  return (
    <CotacaoDaCasa c={data} falhou={isError} texto={texto} cotacao={cotacao} aoMudar={aoMudar} />
  );
}

export function TelaBilhetes() {
  const { data, error } = useBilhetes();
  // O mesmo retrato da aba Ao vivo (ja relido pelo App).
  const leituraAoVivo = useAoVivo();
  const aoVivo = leituraAoVivo.data;
  const listaDeJogos = useJogos().data;
  // O dia nao fica guardado: recarregou amanha, abre no dia novo.
  const [diaEscolhido, setDia] = useState("");
  const [escolhas, setEscolhas] = useGuardado("bilhetes-filtros", TODOS);

  const jogos: JogosAoVivo = useMemo(
    () => new Map((aoVivo?.jogos ?? []).map(j => [j.id, j])),
    [aoVivo],
  );
  // O estado de agora dos bilhetes que aguardam (o resto vem no bilhetes.json).
  const estados: EstadosAoVivo = useMemo(() => aoVivo?.bilhetes ?? {}, [aoVivo]);
  // Os escudos e nomes curtos, dos jogos que o painel ainda tem.
  const previstos: JogosPrevistos = useMemo(
    () => new Map((listaDeJogos ?? []).map(j => [j.fixture_id, j])),
    [listaDeJogos],
  );
  const dias = useMemo(
    () => [...new Set((data?.bilhetes ?? []).map(b => b.dia))].sort().reverse(),
    [data],
  );
  const filtro: Filtro = useMemo(
    () => ({ ...escolhas, dia: diaEscolhido || diaDeAbertura(dias) }),
    [escolhas, diaEscolhido, dias],
  );

  const doDia = useMemo(
    () => (data?.bilhetes ?? []).filter(b => b.dia === filtro.dia),
    [data, filtro.dia],
  );
  // O placar do dia conta o dia inteiro, com o resultado de fora (ele e o
  // proprio filtro de resultado); a lista, so o que passa em tudo.
  const resumo = useMemo(
    () =>
      resumoDoDia(
        doDia.filter(b => passaNoFiltro(b, { ...filtro, resultado: "todos" }, estados)),
        estados,
      ),
    [doDia, estados, filtro],
  );
  // Bilhete aguardando e o ao vivo ainda nao chegou: o placar do dia seria
  // o do bilhetes.json (de quando o pipeline rodou) e mudaria segundos
  // depois. Ate o ao vivo responder (ou falhar), "–" (01/10/2026).
  const conferindo =
    !aoVivo && !leituraAoVivo.isError && doDia.some(b => b.situacao === "aguardando");
  const secoes = useMemo(() => {
    const visiveis = doDia.filter(b => passaNoFiltro(b, filtro, estados));
    return SECOES.map(([fase, titulo]) => ({
      fase,
      titulo,
      lista: visiveis
        .filter(b => estadoDe(b, estados).fase === fase)
        .sort(ordemDaSecao(fase, estados)),
    })).filter(s => s.lista.length);
  }, [doDia, estados, filtro]);
  const [vista, setVista] = useGuardado<Vista>("bilhetes-vista", "dia");
  // O que foi digitado em cada bilhete: trocar de bilhete e voltar nao apaga.
  const [cotacoes, setCotacoes] = useGuardado<Record<string, string>>("bilhetes-cotacoes", {});
  const todos = secoes.flatMap(s => s.lista);
  const { ativo, emTelaCheia, painel, escolher, fechar } = useEscolhido(
    todos,
    b => b.id,
    vista === "dia",
  );

  if (!data)
    return (
      <section>
        <Carregando erro={error} esqueleto={<EsqueletoDeBilhetes />} />
      </section>
    );
  const quantos = todos.length;
  const hoje = diaEmBrasilia();
  const amanha = diaEmBrasilia(1);
  const paineis = [
    { id: "placar", painel: <Placar r={data.resumo} /> },
    { id: "odd-final", painel: <ContraAOddFinal o={data.odd_final} /> },
    { id: "falhas", painel: <Falhas f={data.resumo.falhas} /> },
    { id: "errar", painel: <ErrarOEsperado faixas={data.resumo.faixas} /> },
    ...(data.fases ?? []).map(f => ({
      id: f.titulo,
      painel: <Estrategias titulo={f.titulo} lista={f.estrategias} />,
    })),
    { id: "familias", painel: <Familias lista={data.familias} /> },
  ];
  const mudar = ({ dia, ...mudanca }: Partial<Filtro>) => {
    if (dia !== undefined) setDia(dia);
    setEscolhas({ ...escolhas, ...mudanca });
  };

  return (
    <section className={bilhetesCss.bl}>
      <div className={controlesCss.chips} role="tablist" aria-label="Vista">
        {(
          [
            ["dia", "Do dia"],
            ["montar", "Montar o meu"],
            ["analise", "Análise do modelo"],
          ] as [Vista, string][]
        ).map(([id, nome]) => (
          <button
            type="button"
            key={id}
            role="tab"
            aria-selected={vista === id}
            className={cx(controlesCss.chip, vista === id ? controlesCss.on : undefined)}
            onClick={() => setVista(id)}
          >
            {nome}
          </button>
        ))}
      </div>
      {vista === "montar" ? (
        <MontarBilhete
          aoGuardar={({ id, dia }) => {
            // Abre no bilhete novo, sem filtro que o esconda.
            setDia(dia);
            setEscolhas(TODOS);
            escolher(id);
            setVista("dia");
          }}
        />
      ) : vista === "analise" ? (
        <Mosaico
          itens={paineis}
          chave={p => p.id}
          peso={() => 400}
          larguraMinima={600}
          render={p => p.painel}
        />
      ) : (
        <>
          {dias.includes(hoje) && dias.includes(amanha) && (
            <ChipsDia
              opcoes={[
                [hoje, "Jogos de hoje"],
                [amanha, "Jogos de amanhã"],
              ]}
              atual={filtro.dia}
              aoTrocar={setDia}
            />
          )}
          <div className={bilhetesCss.blTopo}>
            {/* O que ja tem numero primeiro; o vazio e uma linha so. */}
            {data.fases
              ?.toSorted((a, b) => Number(!a.conferidos) - Number(!b.conferidos))
              .map(f => (
                <Prometido key={f.titulo} f={f} />
              ))}
          </div>
          <RolandoAgora bilhetes={doDia} jogos={jogos} />
          <div className={bilhetesCss.blTopo}>
            <ResumoDoDia
              resumo={resumo}
              conferindo={conferindo}
              escolhido={filtro.resultado}
              aoEscolher={resultado => mudar({ resultado })}
            />
          </div>
          <Filtros filtro={filtro} dias={dias} quantos={quantos} aoMudar={mudar} />
          {quantos ? (
            <div className={cx(listaCss.tela, listaCss.semFiltros)}>
              <Lista>
                {secoes.map(({ fase, titulo, lista }) => (
                  <details key={fase} className={listaCss.grupo} open>
                    <summary>
                      <span className={listaCss.grupoNome}>{titulo}</span>
                      <span className={listaCss.grupoN}>{lista.length}</span>
                    </summary>
                    {lista.map(b => (
                      <LinhaDoBilhete
                        key={b.id}
                        b={b}
                        estados={estados}
                        jogos={jogos}
                        ativa={b.id === ativo?.id}
                        aoEscolher={() => escolher(b.id)}
                      />
                    ))}
                  </details>
                ))}
              </Lista>
              <section
                ref={painel}
                aria-label="Detalhes do bilhete"
                // biome-ignore lint/a11y/noNoninteractiveTabindex: regiao rolavel, o teclado precisa chegar nela
                tabIndex={0}
                className={cx(
                  listaCss.painelCol,
                  listaCss.soCard,
                  emTelaCheia ? listaCss.aberto : undefined,
                )}
              >
                {ativo && (
                  <div className={cx(listaCss.painel, listaCss.limpo)}>
                    <button type="button" className={listaCss.voltar} onClick={fechar}>
                      ‹ Voltar à lista
                    </button>
                    <CartaoDoBilhete
                      key={ativo.id}
                      b={ativo}
                      jogos={jogos}
                      estados={estados}
                      previstos={previstos}
                      cotacao={
                        <>
                          <OddFinalDoBilhete o={ativo.odd_final} />
                          {estadoDe(ativo, estados).fase !== "decidido" && (
                            <ContraACasa
                              id={ativo.id}
                              texto={cotacoes[ativo.id] ?? ""}
                              aoMudar={texto => setCotacoes({ ...cotacoes, [ativo.id]: texto })}
                            />
                          )}
                          {ativo.origem === "manual" &&
                            estadoDe(ativo, estados).fase === "esperando" && (
                              <Apagar id={ativo.id} />
                            )}
                        </>
                      }
                    />
                  </div>
                )}
              </section>
            </div>
          ) : (
            <div className={basicosCss.empty}>Nenhum bilhete com esses filtros neste dia.</div>
          )}
        </>
      )}
    </section>
  );
}
