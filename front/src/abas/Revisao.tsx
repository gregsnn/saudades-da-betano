// Aba Revisao: previsto x aconteceu, por liga e rodada, com a variacao
// natural na conta (modelo/revisao.py).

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
import { Aviso, Carregando } from "../componentes/basicos";
import { EsqueletoDeTabela } from "../componentes/Esqueletos";
import { Mosaico } from "../componentes/Mosaico";
import { propsDeAbrir } from "../navegacao";
import abreJogoCss from "../ui/abreJogo.module.css";
import basicosCss from "../ui/basicos.module.css";
import { cx } from "../ui/cx";
import { slug } from "../util/ligas";
import { diaMes, pct } from "../util/numeros";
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
      Gols por jogo: previsto <b>{g.por_jogo_esperado.toFixed(2)}</b>, saiu{" "}
      <b>{g.por_jogo_saiu.toFixed(2)}</b> <Veredito v={g.veredito} />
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
            <th />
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
        {j.gols_esperados != null && ` · previstos ${j.gols_esperados.toFixed(1)} gols`}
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

function Liga({ l, aberta }: { l: LigaRevisada; aberta: boolean }) {
  const a = l.acumulado;
  // Liga com erro sistematico abre sozinha: e o que precisa ser visto.
  const alerta = [a.gols, a.surpresa_1x2, ...a.mercados].filter(
    x => x && x.veredito === "erro sistemático",
  ).length;
  const n = l.competicoes?.length ?? 0;
  return (
    <details className={css.rvLiga} open={aberta || alerta > 0}>
      <summary>
        <span className={css.rvNome}>{l.liga}</span>
        {n > 0 && (
          <span className={css.rvSub}>
            soma de {n} {n === 1 ? "competição" : "competições"}
          </span>
        )}
        {alerta ? (
          <Veredito v="erro sistemático" />
        ) : (
          <span className={css.rvSub}>{a.jogos} jogos conferidos · sem erro repetido</span>
        )}
      </summary>
      <div className={css.rvCorpo}>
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
    </details>
  );
}

export function TelaRevisao({ campeonato }: { campeonato: string | null }) {
  const { data, error } = useRevisao();
  if (!data) return <Carregando erro={error} esqueleto={<EsqueletoDeTabela blocos={2} />} />;
  const ligas = data.ligas.filter(l => !campeonato || slug(l.liga) === campeonato);
  return (
    <section>
      <Aviso>
        <b>O modelo errou, ou só deu azar?</b> Chance não é certeza: 60% de vitória quer dizer que
        em 4 de cada 10 jogos assim o favorito <b>não</b> vence. Por isso cada número aqui é
        comparado com o que o próprio modelo esperava, <b>contando a variação natural</b>.
        <br />
        <br />
        <Veredito v="dentro do esperado" /> a rodada ficou na faixa normal de sorteio.{" "}
        <Veredito v="fora do esperado" /> passou de dois desvios: vale olhar, mas uma rodada assim
        em cada vinte é puro acaso. <Veredito v="erro sistemático" /> o mesmo desvio se repete em 30
        jogos ou mais da liga: aí é o modelo, não o sorteio.
      </Aviso>
      {ligas.length ? (
        <Mosaico
          itens={ligas}
          chave={l => l.liga}
          peso={() => 400}
          larguraMinima={640}
          recomeco={campeonato ?? ""}
          render={l => <Liga l={l} aberta={!!campeonato} />}
        />
      ) : (
        <div className={basicosCss.empty}>
          Ainda não há jogos conferidos. A revisão aparece depois da primeira rodada com previsão
          registrada.
        </div>
      )}
    </section>
  );
}
