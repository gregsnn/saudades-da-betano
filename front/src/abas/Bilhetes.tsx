// Aba Bilhetes: simples e multiplas montadas com as chances do modelo, sem
// dinheiro - um jogo de pontos que testa as chances (modelo/bilhetes.py).
// Bilhete que bate devolve valor/chance; com as chances certas, cada um
// devolve em media o que foi colocado. Os do dia saem sozinhos do pipeline
// (modelo/bilhetes_automaticos), uma estrategia por bilhete.
//
// A aba so monta as pecas (componentes/bilhetes/); o que cada bilhete e -
// selo, resultado, fase - vem pronto do servidor, e util/bilhetes.ts so
// escolhe, ordena e conta.

import { startTransition, useEffect, useMemo, useState } from "react";
import { useAoVivo, useBilhetes, useJogos } from "../api/consultas";
import type { Bilhete } from "../api/tipos";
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
import { Falhas, Placar } from "../componentes/bilhetes/Placar";
import { ResumoDoDia } from "../componentes/bilhetes/ResumoDoDia";
import { Estrategias, Familias } from "../componentes/bilhetes/Tabelas";
import { EsqueletoDeBilhetes } from "../componentes/Esqueletos";
import { Mosaico } from "../componentes/Mosaico";
import basicosCss from "../ui/basicos.module.css";
import cartaoCss from "../ui/cartao.module.css";
import {
  type EstadosAoVivo,
  estadoDe,
  type FaseDoBilhete,
  type Filtro,
  ordemDaSecao,
  passaNoFiltro,
  resumoDoDia,
} from "../util/bilhetes";

// A altura de um card de bilhete, estimada pelo que ele mostra: cada jogo,
// cada passo, o roteiro e o motivo da falha (Mosaico so precisa da proporcao).
function pesoDoBilhete(b: Bilhete) {
  return (
    140 +
    b.selecoes.reduce(
      (soma, s) =>
        soma + 110 + 52 * s.chave.split("+").length + (s.roteiro ? 24 : 0) + (s.motivo ? 48 : 0),
      0,
    )
  );
}

// As secoes da lista, como as da aba Ao vivo. Os encerrados logo depois dos
// que estao rolando: o bilhete que acabou de fechar fica a vista.
const SECOES: [FaseDoBilhete, string][] = [
  ["rolando", "Em andamento"],
  ["decidido", "Encerrados"],
  ["esperando", "Ainda não começaram"],
];

const chaveDoBilhete = (b: Bilhete) => b.id;

// Os cards entram em lotes (05/10/2026): banca, placar e filtros aparecem
// primeiro, e os cards do dia vem logo depois, LOTE de cada vez, um lote
// atras do outro. O mosaico mede a altura de cada card ao montar, e isso o
// React nao interrompe: os ~25 de uma vez travavam a tela ~130 ms, e no
// Lighthouse da CI a aba caiu a 87. Lote pequeno fica abaixo dos 50 ms que
// contam como tela travada. O mosaico distribui pela ordem, entao o lote
// novo nao mexe nos cards que ja estao na tela.
const LOTE = 6;

function useEmLotes(total: number, recomeco: string) {
  const [quantos, setQuantos] = useState(LOTE);
  const [recomecoAtual, setRecomecoAtual] = useState(recomeco);
  if (recomecoAtual !== recomeco) {
    setRecomecoAtual(recomeco);
    setQuantos(LOTE);
  }
  useEffect(() => {
    if (quantos >= total) return;
    const proximo = setTimeout(() => startTransition(() => setQuantos(q => q + LOTE)), 0);
    return () => clearTimeout(proximo);
  }, [quantos, total]);
  return quantos;
}

// Quantos cards ficam nas secoes antes da `i` (o lote conta todas juntas).
function antes(secoes: { lista: unknown[] }[], i: number) {
  return secoes.slice(0, i).reduce((soma, s) => soma + s.lista.length, 0);
}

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
  const total = secoes.reduce((soma, s) => soma + s.lista.length, 0);
  const naTela = useEmLotes(
    total,
    `${filtro.dia}|${filtro.forma}|${filtro.nivel}|${filtro.resultado}`,
  );

  if (!data)
    return (
      <section>
        <Carregando erro={error} esqueleto={<EsqueletoDeBilhetes />} />
      </section>
    );
  const quantos = secoes.reduce((soma, s) => soma + s.lista.length, 0);
  const recomeco = `${filtro.dia}|${filtro.forma}|${filtro.nivel}|${filtro.resultado}`;
  const paineis = [
    { id: "banca", painel: <Banca b={data.banca} /> },
    { id: "placar", painel: <Placar r={data.resumo} /> },
    { id: "falhas", painel: <Falhas f={data.resumo.falhas} /> },
    { id: "errar", painel: <ErrarOEsperado faixas={data.resumo.faixas} /> },
    { id: "estrategias", painel: <Estrategias lista={data.estrategias} /> },
    { id: "familias", painel: <Familias lista={data.familias} /> },
  ];
  const mudar = (mudanca: Partial<Filtro>) => setEscolhas(atual => ({ ...atual, ...mudanca }));

  return (
    <section className={bilhetesCss.bl}>
      <Mosaico
        itens={paineis}
        chave={p => p.id}
        peso={() => 400}
        larguraMinima={600}
        render={p => p.painel}
      />
      <Filtros filtro={filtro} dias={dias} quantos={quantos} aoMudar={mudar} />
      <ResumoDoDia
        resumo={resumo}
        conferindo={conferindo}
        escolhido={filtro.resultado}
        aoEscolher={resultado => mudar({ resultado })}
      />
      {secoes.map(({ fase, titulo, lista }, i) => (
        <div key={fase}>
          <div className={cartaoCss.avGrupo}>
            {titulo} · {lista.length}
          </div>
          <Mosaico
            itens={lista.slice(0, Math.max(0, naTela - antes(secoes, i)))}
            chave={chaveDoBilhete}
            peso={pesoDoBilhete}
            recomeco={recomeco}
            render={b => (
              <CartaoDoBilhete b={b} jogos={jogos} estados={estados} previstos={previstos} />
            )}
          />
        </div>
      ))}
      {!quantos && (
        <div className={basicosCss.empty}>Nenhum bilhete com esses filtros neste dia.</div>
      )}
    </section>
  );
}
