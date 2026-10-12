// Aba Ja aconteceram: as duas ultimas rodadas de cada campeonato, quanto
// saiu de gol, contra a media da propria temporada. Os campeonatos numa lista
// e, ao lado, as rodadas do escolhido (o mesmo desenho da aba Jogos).

import { useMemo } from "react";
import { useResultados } from "../api/consultas";
import type { Campeonato, JogoEncerrado, ResumoDaRodada, RodadaEncerrada } from "../api/tipos";
import { Carregando, ComoLer } from "../componentes/basicos";
import { EsqueletoDeTabela } from "../componentes/Esqueletos";
import listaCss from "../componentes/jogo/Lista.module.css";
import { LinhaDeCampeonato } from "../componentes/LinhaDeCampeonato";
import { useEscolhido } from "../componentes/useEscolhido";
import { propsDeAbrir } from "../navegacao";
import abreJogoCss from "../ui/abreJogo.module.css";
import basicosCss from "../ui/basicos.module.css";
import { cx } from "../ui/cx";
import { slug } from "../util/ligas";
import { diaMes, num, pct } from "../util/numeros";
import css from "./Resultados.module.css";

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
      {num(diferenca, 2)} {acima ? "acima" : "abaixo"} da média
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
        <b>{num(r.gols_por_jogo, 2)}</b>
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
        <span className={css.placarPrevimos}>previmos {num(j.previmos.gols_esperados, 1)}</span>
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
  const nome = nomeDaRodada(rodada, posicao);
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

// O nome e as datas de uma rodada, para a lista e para o painel.
function nomeDaRodada(rodada: RodadaEncerrada, posicao: number) {
  // O mata-mata nao tem numero: o nome e a fase ("Quartas de final"). Sem
  // numero nem fase, "Ultima" e "Anterior" e a unica ordenacao honesta.
  return rodada.numero_exato && rodada.numero != null
    ? [`Rodada ${rodada.numero}`, rodada.fase].filter(Boolean).join(" · ")
    : rodada.numero_exato && rodada.fase
      ? rodada.fase
      : posicao === 0
        ? "Última rodada (agrupada por data)"
        : "Rodada anterior (agrupada por data)";
}

// As rodadas do campeonato escolhido, no painel ao lado da lista.
function PainelDoCampeonato({ c, aoFechar }: { c: Campeonato; aoFechar: () => void }) {
  const t = c.temporada;
  return (
    <div className={listaCss.painel}>
      <button type="button" className={listaCss.voltar} onClick={aoFechar}>
        ‹ Voltar à lista
      </button>
      <div className={css.painelCorpo}>
        <div className={css.campeonatoNome}>{c.liga}</div>
        {t && (
          <div className={css.campeonatoMedia}>
            na temporada: <b>{num(t.gols_por_jogo, 2)}</b> gols por jogo · 3 gols ou mais em{" "}
            <b>{pct(t.over_2_5)}</b> · os dois marcam em <b>{pct(t.btts)}</b> · {t.jogos} jogos
          </div>
        )}
        {c.rodadas.map((r, i) => (
          <Rodada key={r.de} rodada={r} temporada={t} posicao={i} />
        ))}
      </div>
    </div>
  );
}

export function TelaResultados({ campeonato }: { campeonato: string | null }) {
  const { data, error } = useResultados();

  // O campeonato que jogou mais recentemente primeiro.
  const lista = useMemo(
    () =>
      (data?.campeonatos ?? [])
        .filter(c => !campeonato || slug(c.liga) === campeonato)
        .sort((a, b) => b.ultimo_jogo.localeCompare(a.ultimo_jogo)),
    [data, campeonato],
  );
  const { ativo, emTelaCheia, escolher, fechar } = useEscolhido(lista, c => c.liga);

  if (!data) return <Carregando erro={error} esqueleto={<EsqueletoDeTabela blocos={2} />} />;

  return (
    <section>
      <ComoLer>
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
      </ComoLer>
      <div className={cx(listaCss.tela, listaCss.largo)}>
        {lista.length ? (
          <>
            <div className={listaCss.lista}>
              <div className={listaCss.grupo}>
                {lista.map(c => {
                  const r = c.rodadas[0];
                  return (
                    <LinhaDeCampeonato
                      key={c.liga}
                      nome={c.liga}
                      apoio={
                        r
                          ? `${nomeDaRodada(r, 0)} · ${r.resumo.jogos} ${r.resumo.jogos === 1 ? "jogo" : "jogos"}`
                          : ""
                      }
                      valor={r ? num(r.resumo.gols_por_jogo, 2) : "–"}
                      legenda="gols por jogo"
                      selo={r && <ContraAMedia diferenca={r.diferenca_de_gols} />}
                      ativa={c.liga === ativo?.liga}
                      aoEscolher={() => escolher(c.liga)}
                    />
                  );
                })}
              </div>
            </div>
            <section
              aria-label="Detalhes do jogo"
              // biome-ignore lint/a11y/noNoninteractiveTabindex: regiao rolavel, o teclado precisa chegar nela
              tabIndex={0}
              className={cx(listaCss.painelCol, emTelaCheia ? listaCss.aberto : undefined)}
            >
              {ativo && <PainelDoCampeonato key={ativo.liga} c={ativo} aoFechar={fechar} />}
            </section>
          </>
        ) : (
          <div className={basicosCss.empty} style={{ gridArea: "lista" }}>
            Nenhum campeonato encontrado.
          </div>
        )}
      </div>
    </section>
  );
}
