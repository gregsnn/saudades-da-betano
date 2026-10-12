// Aba Revisao: previsto x aconteceu, por liga e rodada, com a variacao
// natural na conta (modelo/revisao.py).

import { useMemo } from "react";
import { useRevisao } from "../api/consultas";
import type {
  GolsRevisados,
  JogoRevisado,
  LigaRevisada,
  MercadoRevisado,
  ResumoRevisado,
  SurpresaRevisada,
  Veredito as TipoVeredito,
} from "../api/tipos";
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
import css from "./Revisao.module.css";

// Os jogos de uma rodada, do mais surpreendente: os primeiros ficam a vista
// (uma rodada de selecoes chega a ter mais de cem jogos).
const JOGOS_A_VISTA = 8;

const CLASSE_DO_VEREDITO: Record<string, string> = {
  "dentro do esperado": "dentro",
  "fora do esperado": "fora",
  "erro sistemático": "sistematico",
};

function Veredito({ v }: { v: TipoVeredito }) {
  return <span className={cx(css.rvVeredito, css[CLASSE_DO_VEREDITO[v] ?? ""])}>{v}</span>;
}

function Gols({ g }: { g?: GolsRevisados | null }) {
  if (!g) return null;
  return (
    <div className={css.rvLinha}>
      Gols por jogo: previsto <b>{num(g.por_jogo_esperado, 2)}</b>, saiu{" "}
      <b>{num(g.por_jogo_saiu, 2)}</b> <Veredito v={g.veredito} />
    </div>
  );
}

function Surpresa({ s }: { s?: SurpresaRevisada | null }) {
  if (!s) return null;
  const texto =
    s.real > s.esperada
      ? "os resultados surpreenderam mais do que o modelo esperava"
      : "os resultados surpreenderam menos do que o modelo esperava";
  return (
    <div className={css.rvLinha}>
      Quem venceu: {texto} <Veredito v={s.veredito} />
    </div>
  );
}

function Mercados({ mercados }: { mercados: MercadoRevisado[] }) {
  if (!mercados.length) return null;
  // Num celular a coluna do veredito passa da borda do card: a tabela rola
  // dentro dela mesma, como as tabelas do Desempenho.
  return (
    <div className={basicosCss.tabelaRolavel}>
      <table className={css.rvTabela}>
        <thead>
          <tr>
            <th>mercado</th>
            <th>previsto</th>
            <th>aconteceu</th>
            <th>veredito</th>
          </tr>
        </thead>
        <tbody>
          {mercados.map(m => (
            <tr key={m.mercado}>
              <td>{m.mercado}</td>
              <td>{pct(m.previsto)}</td>
              <td>{pct(m.aconteceu)}</td>
              <td>
                <Veredito v={m.veredito} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Resumo({ r }: { r: ResumoRevisado }) {
  return (
    <>
      <Gols g={r.gols} />
      <Surpresa s={r.surpresa_1x2} />
      <Mercados mercados={r.mercados} />
    </>
  );
}

function JogoConferido({ j }: { j: JogoRevisado }) {
  const id = j.fixture_id;
  return (
    <div
      className={cx(css.rvJogo, id ? abreJogoCss.abreJogo : undefined)}
      {...(id ? propsDeAbrir(id) : {})}
    >
      <span>
        {diaMes(j.data)} · {j.casa}{" "}
        <b>
          {j.gols_casa}–{j.gols_fora}
        </b>{" "}
        {j.fora}
        {j.gols_esperados != null && ` · previstos ${num(j.gols_esperados, 1)} gols`}
      </span>
      <span>
        {j.chance_do_resultado != null && `o resultado tinha ${pct(j.chance_do_resultado)} `}
        {j.rotulo && (
          <span className={cx(css.rvRotulo, j.rotulo === "zebra" ? undefined : css.favorito)}>
            {j.rotulo}
          </span>
        )}
      </span>
    </div>
  );
}

// Quantos veredictos "erro sistematico" a liga tem: o que precisa ser visto.
function alertasDaLiga(l: LigaRevisada) {
  const a = l.acumulado;
  return [a.gols, a.surpresa_1x2, ...a.mercados].filter(x => x && x.veredito === "erro sistemático")
    .length;
}

// A liga escolhida, no painel ao lado da lista: tudo que ja foi conferido e,
// por rodada, o resumo e os jogos do mais surpreendente ao mais esperado.
function PainelDaLiga({ l, aoFechar }: { l: LigaRevisada; aoFechar: () => void }) {
  const a = l.acumulado;
  const n = l.competicoes?.length ?? 0;
  return (
    <div className={listaCss.painel}>
      <button type="button" className={listaCss.voltar} onClick={aoFechar}>
        ‹ Voltar à lista
      </button>
      <div className={css.rvCorpo}>
        <div className={css.rvNome}>{l.liga}</div>
        {n > 0 && (
          <div className={css.rvSub}>
            soma de {n} {n === 1 ? "competição" : "competições"}
          </div>
        )}
        <div className={css.rvTitulo}>Tudo que já foi conferido nesta liga · {a.jogos} jogos</div>
        <Resumo r={a} />
        {l.rodadas.map((r, i) => (
          <div key={r.de}>
            <div className={css.rvTitulo}>
              {i === 0 ? "Última rodada" : "Rodada anterior"} ·{" "}
              {r.de === r.ate ? diaMes(r.de) : `${diaMes(r.de)} a ${diaMes(r.ate)}`} ·{" "}
              {r.resumo.jogos} jogos
            </div>
            <Resumo r={r.resumo} />
            <div className={css.rvTitulo}>Do mais surpreendente ao mais esperado</div>
            {r.jogos.slice(0, JOGOS_A_VISTA).map((j, k) => (
              <JogoConferido key={k} j={j} />
            ))}
            {r.jogos.length > JOGOS_A_VISTA && (
              <details className={css.rvMais}>
                <summary>ver os outros {r.jogos.length - JOGOS_A_VISTA} jogos</summary>
                {r.jogos.slice(JOGOS_A_VISTA).map((j, k) => (
                  <JogoConferido key={k} j={j} />
                ))}
              </details>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

export function TelaRevisao({ campeonato }: { campeonato: string | null }) {
  const { data, error } = useRevisao();
  // As ligas com erro sistematico primeiro: e o que precisa ser visto.
  const ligas = useMemo(
    () =>
      (data?.ligas ?? [])
        .filter(l => !campeonato || slug(l.liga) === campeonato)
        .map((l, i) => ({ l, i, alerta: alertasDaLiga(l) }))
        .sort((x, y) => (y.alerta > 0 ? 1 : 0) - (x.alerta > 0 ? 1 : 0) || x.i - y.i)
        .map(({ l }) => l),
    [data, campeonato],
  );
  const { ativo, emTelaCheia, escolher, fechar } = useEscolhido(ligas, l => l.liga);
  if (!data) return <Carregando erro={error} esqueleto={<EsqueletoDeTabela blocos={2} />} />;
  return (
    <section>
      <ComoLer>
        <b>O modelo errou, ou só deu azar?</b> Chance não é certeza: 60% de vitória quer dizer que
        em 4 de cada 10 jogos assim o favorito <b>não</b> vence. Por isso cada número aqui é
        comparado com o que o próprio modelo esperava, <b>contando a variação natural</b>.
        <br />
        <br />
        <Veredito v="dentro do esperado" /> a rodada ficou na faixa normal de sorteio.{" "}
        <Veredito v="fora do esperado" /> passou de dois desvios: vale olhar, mas uma rodada assim
        em cada vinte é puro acaso. <Veredito v="erro sistemático" /> o mesmo desvio se repete em 30
        jogos ou mais da liga: aí é o modelo, não o sorteio.
      </ComoLer>
      {ligas.length ? (
        <div className={cx(listaCss.tela, listaCss.largo)}>
          <div className={listaCss.lista}>
            <div className={listaCss.grupo}>
              {ligas.map(l => {
                const g = l.acumulado.gols;
                return (
                  <LinhaDeCampeonato
                    key={l.liga}
                    nome={l.liga}
                    apoio={`${l.acumulado.jogos} ${l.acumulado.jogos === 1 ? "jogo conferido" : "jogos conferidos"}${g ? ` · previsto ${num(g.por_jogo_esperado, 2)} gols por jogo` : ""}`}
                    valor={g ? num(g.por_jogo_saiu, 2) : "–"}
                    legenda="saíram por jogo"
                    // So o alerta ganha selo: "sem erro repetido" e o normal.
                    selo={alertasDaLiga(l) ? <Veredito v="erro sistemático" /> : null}
                    ativa={l.liga === ativo?.liga}
                    aoEscolher={() => escolher(l.liga)}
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
            {ativo && <PainelDaLiga key={ativo.liga} l={ativo} aoFechar={fechar} />}
          </section>
        </div>
      ) : (
        <div className={basicosCss.empty}>
          Ainda não há jogos conferidos. A revisão aparece depois da primeira rodada com previsão
          registrada.
        </div>
      )}
    </section>
  );
}
