// Aba Ja aconteceram: as duas ultimas rodadas de cada campeonato, quanto
// saiu de gol, contra a media da propria temporada.

import { useDeferredValue, useMemo, useState } from "react";
import { useResultados } from "../api/consultas";
import type { Campeonato, JogoEncerrado, ResumoDaRodada, RodadaEncerrada } from "../api/tipos";
import { useAosPoucos } from "../componentes/AosPoucos";
import { Barreira } from "../componentes/Barreira";
import { Aviso, Busca, Carregando, Escolha } from "../componentes/basicos";
import { EsqueletoDeTabela } from "../componentes/Esqueletos";
import { propsDeAbrir } from "../navegacao";
import abreJogoCss from "../ui/abreJogo.module.css";
import basicosCss from "../ui/basicos.module.css";
import controlesCss from "../ui/controles.module.css";
import { cx } from "../ui/cx";
import { slug } from "../util/ligas";
import { diaMes, pct } from "../util/numeros";
import css from "./Resultados.module.css";

const OPCOES_DE_ORDEM = [
  ["recente", "Campeonato que jogou mais recentemente"],
  ["gols", "Rodada com mais gols primeiro"],
  ["fuga", "Rodada que mais fugiu da média primeiro"],
] as const;

// A diferenca para a media da temporada. Menos de 0,2 gol nao merece cor:
// e a oscilacao normal de dez jogos.
function ContraAMedia({ diferenca }: { diferenca?: number | null }) {
  if (diferenca == null) return null;
  if (Math.abs(diferenca) < 0.2)
    return <span className={cx(css.contra, css.igual)}>na média da temporada</span>;
  const acima = diferenca > 0;
  return (
    <span className={cx(css.contra, acima ? css.acima : css.abaixo)}>
      {acima ? "+" : ""}
      {diferenca.toFixed(2)} {acima ? "acima" : "abaixo"} da média
    </span>
  );
}

function ContraATemporada({ valor, base }: { valor: number; base?: number }) {
  if (base === undefined) return null;
  const d = valor - base;
  if (Math.abs(d) < 0.05)
    return <span className={cx(css.contra, css.igual)}>igual à temporada</span>;
  return (
    <span className={cx(css.contra, d > 0 ? css.acima : css.abaixo)}>
      {d > 0 ? "+" : ""}
      {Math.round(d * 100)} pontos
    </span>
  );
}

function Numeros({
  rodada,
  temporada,
}: {
  rodada: RodadaEncerrada;
  temporada?: ResumoDaRodada | null;
}) {
  const r = rodada.resumo;
  return (
    <div className={css.numeros}>
      <div className={css.numero}>
        <b>{r.gols_por_jogo.toFixed(2)}</b>
        <span>gols por jogo · {r.gols} no total</span>
        <ContraAMedia diferenca={rodada.diferenca_de_gols} />
      </div>
      <div className={css.numero}>
        <b>{pct(r.over_2_5)}</b>
        <span>dos jogos com 3 gols ou mais</span>
        <ContraATemporada valor={r.over_2_5} base={temporada?.over_2_5} />
      </div>
      <div className={css.numero}>
        <b>{pct(r.btts)}</b>
        <span>com os dois times marcando</span>
        <ContraATemporada valor={r.btts} base={temporada?.btts} />
      </div>
      <div className={css.numero}>
        <b>{pct(r.casa_venceu)}</b>
        <span>vitórias do mandante</span>
        <ContraATemporada valor={r.casa_venceu} base={temporada?.casa_venceu} />
      </div>
    </div>
  );
}

// O que dissemos antes do jogo, ao lado do placar: e onde da para ver o
// modelo errando com nome e placar.
function Placar({ j }: { j: JogoEncerrado }) {
  return (
    // So o jogo que o modelo previu esta no banco: e o que abre o modal.
    <div
      className={cx(css.placar, j.previmos ? abreJogoCss.abreJogo : undefined)}
      {...(j.previmos ? propsDeAbrir(j.fixture_id) : {})}
    >
      <span className={css.placarTimes}>
        {j.casa} <i className={css.contra}>x</i> {j.fora}
      </span>
      <span className={cx(css.placarGols, j.total >= 4 ? css.muitosGols : undefined)}>
        {j.gols_casa}–{j.gols_fora}
      </span>
      {j.previmos && (
        <span className={css.placarPrevimos}>previmos {j.previmos.gols_esperados.toFixed(1)}</span>
      )}
    </div>
  );
}

function Rodada({
  rodada,
  temporada,
  posicao,
}: {
  rodada: RodadaEncerrada;
  temporada?: ResumoDaRodada | null;
  posicao: number;
}) {
  // O mata-mata nao tem numero: o nome e a fase ("Quartas de final"). Sem
  // numero nem fase, "Ultima" e "Anterior" e a unica ordenacao honesta.
  const nome =
    rodada.numero_exato && rodada.numero != null
      ? [`Rodada ${rodada.numero}`, rodada.fase].filter(Boolean).join(" · ")
      : rodada.numero_exato && rodada.fase
        ? rodada.fase
        : posicao === 0
          ? "Última rodada (agrupada por data)"
          : "Rodada anterior (agrupada por data)";
  const datas =
    rodada.de === rodada.ate ? diaMes(rodada.de) : `${diaMes(rodada.de)} a ${diaMes(rodada.ate)}`;
  return (
    <div className={css.rodada}>
      <div className={css.rodadaTopo}>
        <span className={css.rodadaNome}>{nome}</span>
        <span className={css.rodadaDatas}>
          {datas} · {rodada.resumo.jogos} jogos
        </span>
      </div>
      <Numeros rodada={rodada} temporada={temporada} />
      <div className={css.placares}>
        {rodada.jogos.map(j => (
          <Placar key={j.fixture_id} j={j} />
        ))}
      </div>
    </div>
  );
}

function CampeonatoEncerrado({ c }: { c: Campeonato }) {
  const t = c.temporada;
  return (
    <details className={css.campeonato} open>
      <summary>
        <span className={css.campeonatoNome}>{c.liga}</span>
        {t && (
          <span className={css.campeonatoMedia}>
            na temporada: <b>{t.gols_por_jogo.toFixed(2)}</b> gols por jogo · 3 gols ou mais em{" "}
            <b>{pct(t.over_2_5)}</b> · os dois marcam em <b>{pct(t.btts)}</b> · {t.jogos} jogos
          </span>
        )}
      </summary>
      {c.rodadas.map((r, i) => (
        <Rodada key={r.de} rodada={r} temporada={t} posicao={i} />
      ))}
    </details>
  );
}

export function TelaResultados({ campeonato }: { campeonato: string | null }) {
  const { data, error } = useResultados();
  const [busca, setBusca] = useState("");
  // A lista segue a busca um instante depois (a digitacao nunca espera).
  const buscaDaLista = useDeferredValue(busca);
  const [ordem, setOrdem] = useState<string>("recente");

  const lista = useMemo(() => {
    if (!data) return [];
    const termo = buscaDaLista.trim().toLowerCase();
    const filtrados = data.campeonatos
      .filter(c => !campeonato || slug(c.liga) === campeonato)
      .filter(
        c =>
          !termo ||
          c.liga.toLowerCase().includes(termo) ||
          c.rodadas.some(r =>
            r.jogos.some(j => `${j.casa} ${j.fora}`.toLowerCase().includes(termo)),
          ),
      );
    const primeira = (c: Campeonato) => c.rodadas[0];
    const chave = {
      recente: (c: Campeonato) => c.ultimo_jogo,
      gols: (c: Campeonato) => -(primeira(c)?.resumo.gols_por_jogo ?? 0),
      fuga: (c: Campeonato) => -Math.abs(primeira(c)?.diferenca_de_gols ?? 0),
    }[ordem as "recente"];
    const ordenados = [...filtrados].sort((a, b) => (chave(a) > chave(b) ? 1 : -1));
    return ordem === "recente" ? ordenados.reverse() : ordenados;
  }, [data, buscaDaLista, ordem, campeonato]);

  // Um campeonato tem duas rodadas de placares: 6 por lote.
  const { visiveis, fimDaLista } = useAosPoucos(lista, `${campeonato}|${buscaDaLista}|${ordem}`, 6);

  if (!data) return <Carregando erro={error} esqueleto={<EsqueletoDeTabela blocos={2} />} />;

  return (
    <section>
      <Aviso>
        <b>Isto é contexto.</b> Cada campeonato aqui mostra as <b>duas últimas rodadas</b> e quanto
        saiu de gol nelas, ao lado da média da própria temporada. A comparação é sempre do
        campeonato com ele mesmo: a Bundesliga sempre teve mais gol que a Serie A, e saber disso não
        ajuda em nada. O que ajuda é saber que a Serie A saiu 3,9 gols por jogo numa rodada em que a
        média dela é 2,5.
        <br />
        <br />
        Dez jogos não viram tendência: eles mostram o que aconteceu. Se uma rodada saiu muito acima
        da média, o mais provável é que a seguinte volte para perto dela, não que o campeonato tenha
        mudado.
      </Aviso>
      <div className={controlesCss.controls}>
        <div className={controlesCss.barraFiltros}>
          <Busca valor={busca} aoTrocar={setBusca} dica="Buscar campeonato ou time..." />
          <Escolha valor={ordem} opcoes={OPCOES_DE_ORDEM} aoTrocar={setOrdem} rotulo="Ordem" />
        </div>
      </div>
      {lista.length ? (
        <>
          <div className={css.lista}>
            {visiveis.map(c => (
              <Barreira key={c.liga} tamanho="card" onde="campeonato encerrado">
                <CampeonatoEncerrado c={c} />
              </Barreira>
            ))}
          </div>
          {fimDaLista}
        </>
      ) : (
        <div className={basicosCss.empty}>Nenhum campeonato encontrado.</div>
      )}
    </section>
  );
}
