// O card de um bilhete, do jeito que um site de apostas mostra um "criar
// aposta": o nome e quanto paga no topo; cada jogo com os escudos, os times
// um embaixo do outro e o placar ao vivo; cada condicao como um passo da
// linha do tempo - a linha em destaque ("Menos de 4.5") e o mercado embaixo
// ("Total de gols") -, com o estado de cada passo e a contagem ao vivo ao
// lado; e, no rodape, os pontos e quanto volta se bater.

import type {
  Avaliacao,
  Bilhete,
  EstadoDoBilhete,
  JogoAoVivo,
  JogoDaLista,
  Passo,
  Selecao,
} from "../../api/tipos";
import { abrirJogo } from "../../navegacao";
import { comNomes, type EstadosAoVivo, estadoDe } from "../../util/bilhetes";
import { num, pct } from "../../util/numeros";
import { Brasao, Relogio } from "../Brasao";
import { BarraDaLinha, contagemDoPasso } from "../Passo";
import "./Bilhetes.css";

export type JogosPrevistos = Map<number, JogoDaLista>;
export type JogosAoVivo = Map<number, JogoAoVivo>;

// O estado de cada passo: a conferencia oficial da selecao, quando ja veio;
// senao, a provisoria pelo ao vivo; senao, esperando.
// (A provisoria vem pronta do servidor: jogo.conferencia.)
type EstadoDoPasso = Avaliacao["estado"] | "esperando" | "anulada";

function estadoDoPasso(s: Selecao, p: Passo, jogo?: JogoAoVivo): EstadoDoPasso {
  if (s.situacao === "anulada") return "anulada";
  if (s.situacao === "bateu") return "bateu";
  const av = jogo?.conferencia[p.chave];
  if (av) return av.estado;
  return s.situacao === "nao_bateu" ? "caiu" : "esperando";
}

function PassoDoBilhete({ s, p, jogo }: { s: Selecao; p: Passo; jogo?: JogoAoVivo }) {
  const estado = estadoDoPasso(s, p, jogo);
  const n = contagemDoPasso(p, jogo);
  return (
    <li className={`bt-passo ${estado}`}>
      <span className="bt-ponto" role="img" aria-label={estado} />
      <div className="bt-passo-texto">
        <b>{p.linha}</b>
        <span>{p.mercado}</span>
        {n !== null && <BarraDaLinha p={p} n={n} />}
      </div>
    </li>
  );
}

function JogoDoBilhete({
  s,
  jogo,
  previsto,
}: {
  s: Selecao;
  jogo?: JogoAoVivo;
  previsto?: JogoDaLista;
}) {
  const [casaNome, foraNome] = s.jogo.split(" x ");
  const casa = previsto?.home_short ?? casaNome ?? s.jogo;
  const fora = previsto?.away_short ?? foraNome ?? "";
  const [escudoCasa, escudoFora] = s.escudos ?? [
    previsto?.home_crest ?? null,
    previsto?.away_crest ?? null,
  ];
  const lista = s.passos.map(p => comNomes(p, casa, fora));
  // O placar do ao vivo; sem o jogo nele (outro dia), o final da conferencia.
  const placar = jogo && jogo.fase !== "antes" ? jogo.placar : (s.placar_final ?? null);
  return (
    <section className={`bt-jogo ${s.situacao}`}>
      <button
        type="button"
        className="bt-confronto"
        onClick={() => abrirJogo(s.fixture_id)}
        title="Ver o jogo"
      >
        <span className="bt-times">
          <span>
            <Brasao url={escudoCasa} nome={casa} />
            {casa}
          </span>
          <span>
            <Brasao url={escudoFora} nome={fora} />
            {fora}
          </span>
        </span>
        <span className="bt-placar">
          <Relogio jogo={jogo} inicio={s.inicio} encerrado={!!s.placar_final} />
          {placar && (
            <span className="bt-gols">
              <b>{placar[0]}</b>
              <b>{placar[1]}</b>
            </span>
          )}
        </span>
      </button>
      {s.roteiro && <div className="bt-roteiro">{s.roteiro}</div>}
      <ol className="bt-passos">
        {lista.map(p => (
          <PassoDoBilhete key={p.chave} s={s} p={p} jogo={jogo} />
        ))}
      </ol>
      <div className="bt-rodape-jogo">
        <span>
          {pct(s.prob)}
          {s.aproximada && (
            <i
              title="Cartão ou escanteio junto: chance multiplicada e corrigida pelo
            quanto andam juntos, medido em 15 mil jogos"
            >
              {" "}
              ~
            </i>
          )}
        </span>
        {s.ao_vivo && (
          <span>
            montado aos {s.ao_vivo.minuto}', {s.ao_vivo.placar[0]}x{s.ao_vivo.placar[1]}
          </span>
        )}
      </div>
      {s.motivo && <p className={`bt-motivo ${s.motivo_tipo ?? ""}`}>{s.motivo}</p>}
    </section>
  );
}

// O que o bilhete faz na banca: o oficial, depois da conferencia do
// pipeline; antes dela, o que vai fazer pela conferencia provisoria; e,
// com o jogo ainda indefinido, "em jogo".
function movimentoNaTela(
  b: Bilhete,
  provisorio: EstadoDoBilhete["provisorio"],
  paga: number | null,
) {
  const sinal = (v: number) => `${v >= 0 ? "+" : "−"}${num(Math.abs(v), 2)}`;
  if (b.movimento != null) return sinal(b.movimento);
  if (provisorio && b.aposta != null) {
    const vai = provisorio === "bateu" && paga ? b.aposta * paga - b.aposta : -b.aposta;
    return `${sinal(vai)} (provisório)`;
  }
  return "em jogo";
}

export function CartaoDoBilhete({
  b,
  jogos,
  estados,
  previstos,
}: {
  b: Bilhete;
  jogos: JogosAoVivo;
  estados: EstadosAoVivo;
  previstos: JogosPrevistos;
}) {
  const estado = estadoDe(b, estados);
  const provisorio = estado.provisorio;
  const classe = provisorio ? (provisorio === "bateu" ? "bateu" : "nao_bateu") : b.situacao;
  const situacao = provisorio
    ? `${provisorio === "bateu" ? "Bateu" : "Caiu"} (provisório)`
    : b.situacao === "aguardando" && estado.fase === "rolando"
      ? "Em andamento"
      : { aguardando: "Aguardando", bateu: "Bateu", nao_bateu: "Não bateu", anulado: "Anulado" }[
          b.situacao
        ];
  const paga = b.chance ? 1 / b.chance : null;
  return (
    <article className={`bt ${classe}${estado.fase === "rolando" ? " rolando" : ""}`}>
      <header className="bt-topo">
        <span className="bt-bola" aria-hidden="true">
          ⚽
        </span>
        <b className="bt-nome" title={b.estrategia ?? b.nome}>
          {b.titulo ?? b.estrategia ?? b.nome}
        </b>
        {b.chance != null && (
          <span className={`bt-tipo ${b.nivel}`}>
            {b.forma}
            {" · "}
            {b.nivel}
          </span>
        )}
        {paga && (
          <span className="bt-odd" title="Quanto paga: 1 ÷ a chance">
            {num(paga, 2)}
          </span>
        )}
      </header>
      {b.selecoes.map((s, i) => (
        <JogoDoBilhete
          key={i}
          s={s}
          jogo={jogos.get(s.fixture_id)}
          previsto={previstos.get(s.fixture_id)}
        />
      ))}
      <footer className="bt-rodape">
        <div>
          <span>Aposta</span>
          <b>{b.aposta != null ? num(b.aposta, 2) : "–"}</b>
        </div>
        <div>
          <span>Volta se bater</span>
          <b>{paga && b.aposta != null ? num(b.aposta * paga, 2) : "–"}</b>
        </div>
        <div className={`bt-situacao ${classe}`}>
          <span>{situacao}</span>
          <b>{movimentoNaTela(b, provisorio, paga)}</b>
        </div>
      </footer>
    </article>
  );
}
