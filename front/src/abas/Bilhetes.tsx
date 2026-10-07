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
// Duas vistas: "Do dia" (a banca, o placar do dia e os bilhetes numa lista,
// com o escolhido aberto num painel ao lado - o mesmo desenho de Jogos) e
// "Análise" (como o modelo foi: calibracao, estrategias, familias).

import { useEffect, useMemo, useState } from "react";
import { useAoVivo, useBilhetes, useJogos } from "../api/consultas";
import { Carregando } from "../componentes/basicos";
import { Banca } from "../componentes/bilhetes/Banca";
import bilhetesCss from "../componentes/bilhetes/bilhetes.module.css";
import {
  CartaoDoBilhete,
  type JogosAoVivo,
  type JogosPrevistos,
} from "../componentes/bilhetes/CartaoDoBilhete";
import { ErrarOEsperado } from "../componentes/bilhetes/ErrarOEsperado";
import { Filtros } from "../componentes/bilhetes/Filtros";
import { LinhaDoBilhete } from "../componentes/bilhetes/LinhaDoBilhete";
import { Falhas, Placar } from "../componentes/bilhetes/Placar";
import { ResumoDoDia } from "../componentes/bilhetes/ResumoDoDia";
import { Estrategias, Familias } from "../componentes/bilhetes/Tabelas";
import { EsqueletoDeBilhetes } from "../componentes/Esqueletos";
import listaCss from "../componentes/jogo/Lista.module.css";
import { Mosaico } from "../componentes/Mosaico";
import { useMidia } from "../componentes/midia";
import basicosCss from "../ui/basicos.module.css";
import controlesCss from "../ui/controles.module.css";
import { cx } from "../ui/cx";
import {
  type EstadosAoVivo,
  estadoDe,
  type FaseDoBilhete,
  type Filtro,
  ordemDaSecao,
  passaNoFiltro,
  resumoDoDia,
} from "../util/bilhetes";

// As secoes da lista, como as da aba Ao vivo. Os encerrados logo depois dos
// que estao rolando: o bilhete que acabou de fechar fica a vista.
const SECOES: [FaseDoBilhete, string][] = [
  ["rolando", "Em andamento"],
  ["decidido", "Encerrados"],
  ["esperando", "Ainda não começaram"],
];

type Vista = "dia" | "analise";

export function TelaBilhetes() {
  const { data, error } = useBilhetes();
  // O mesmo retrato da aba Ao vivo (ja relido a cada 30 s pelo App).
  const leituraAoVivo = useAoVivo();
  const aoVivo = leituraAoVivo.data;
  const listaDeJogos = useJogos().data;
  const [escolhas, setEscolhas] = useState<Omit<Filtro, "dia"> & { dia: string }>({
    dia: "",
    forma: "todas",
    nivel: "todos",
    resultado: "todos",
  });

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
  // Sem escolha, o dia mais novo (o de hoje, quando ja tem bilhete).
  const filtro: Filtro = useMemo(
    () => ({ ...escolhas, dia: escolhas.dia || dias[0] || "" }),
    [escolhas, dias],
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
  const [vista, setVista] = useState<Vista>("dia");
  const [escolhido, setEscolhido] = useState<string | null>(null);
  const largo = useMidia("(min-width: 1100px)");
  const todos = secoes.flatMap(s => s.lista);
  // O bilhete aberto no painel: o que a pessoa escolheu, se ainda esta na
  // lista; em tela larga, na falta dele, o primeiro - para o painel nao ficar
  // vazio.
  const escolhidoNaLista = todos.find(b => b.id === escolhido) ?? null;
  const ativo = escolhidoNaLista ?? (largo ? (todos[0] ?? null) : null);
  const emTelaCheia = vista === "dia" && escolhidoNaLista !== null && !largo;
  // O painel por cima da lista (celular): a pagina de tras nao rola.
  useEffect(() => {
    if (!emTelaCheia) return;
    document.body.classList.add("gaveta-aberta");
    return () => document.body.classList.remove("gaveta-aberta");
  }, [emTelaCheia]);

  if (!data)
    return (
      <section>
        <Carregando erro={error} esqueleto={<EsqueletoDeBilhetes />} />
      </section>
    );
  const quantos = todos.length;
  const paineis = [
    { id: "placar", painel: <Placar r={data.resumo} /> },
    { id: "falhas", painel: <Falhas f={data.resumo.falhas} /> },
    { id: "errar", painel: <ErrarOEsperado faixas={data.resumo.faixas} /> },
    { id: "estrategias", painel: <Estrategias lista={data.estrategias} /> },
    { id: "familias", painel: <Familias lista={data.familias} /> },
  ];
  const mudar = (mudanca: Partial<Filtro>) => setEscolhas(atual => ({ ...atual, ...mudanca }));

  return (
    <section className={bilhetesCss.bl}>
      <div className={controlesCss.chips} role="tablist" aria-label="Vista">
        {(
          [
            ["dia", "Do dia"],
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
      {vista === "analise" ? (
        <Mosaico
          itens={paineis}
          chave={p => p.id}
          peso={() => 400}
          larguraMinima={600}
          render={p => p.painel}
        />
      ) : (
        <>
          <div className={bilhetesCss.blTopo}>
            <Banca b={data.banca} />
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
              <div className={listaCss.lista}>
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
                        ativa={b.id === ativo?.id}
                        aoEscolher={() => setEscolhido(b.id)}
                      />
                    ))}
                  </details>
                ))}
              </div>
              <aside
                className={cx(
                  listaCss.painelCol,
                  listaCss.soCard,
                  emTelaCheia ? listaCss.aberto : undefined,
                )}
              >
                {ativo && (
                  <div className={cx(listaCss.painel, listaCss.limpo)}>
                    <button
                      type="button"
                      className={listaCss.voltar}
                      onClick={() => setEscolhido(null)}
                    >
                      ‹ Voltar à lista
                    </button>
                    <CartaoDoBilhete
                      key={ativo.id}
                      b={ativo}
                      jogos={jogos}
                      estados={estados}
                      previstos={previstos}
                    />
                  </div>
                )}
              </aside>
            </div>
          ) : (
            <div className={basicosCss.empty}>Nenhum bilhete com esses filtros neste dia.</div>
          )}
        </>
      )}
    </section>
  );
}
