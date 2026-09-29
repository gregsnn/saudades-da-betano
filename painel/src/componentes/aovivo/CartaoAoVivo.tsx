// O card de um jogo na aba Ao vivo, na mesma linguagem do card de bilhete:
// o campeonato e o relogio no topo; os escudos, os times e o placar; cada
// mercado como um passo - a linha em destaque e o mercado embaixo -, com a
// chance de agora e quanto ela andou desde antes do jogo. Os mercados mudam
// com o jogo (acompanhamento.mercados_do_card): os mais provaveis de agora,
// de gols a cartoes, escanteios, chutes, faltas e defesas; os numeros do
// FotMob e a linha do tempo dos lances.

import type { JogoAoVivo } from "../../api/tipos";
import { abrirJogo } from "../../navegacao";
import { Brasao, Relogio } from "../../ui/Brasao";
import cartaoCss from "../../ui/cartao.module.css";
import { cx } from "../../ui/cx";
import { BarraDaLinha, contagemDoPasso, LinhaDoPasso, Passos } from "../../ui/Passo";
import { hora, pct } from "../../util/numeros";
import css from "./CartaoAoVivo.module.css";
import { Estatisticas, LinhaDoTempo } from "./LancesAoVivo";

const RODANDO = new Set(["1t", "intervalo", "2t"]);

function Andou({ antes, agora }: { antes: number; agora: number }) {
  const pontos = Math.round((agora - antes) * 100);
  if (Math.abs(pontos) < 1) return <span className={cx(css.av2Andou, css.igual)}>=</span>;
  return (
    <span
      className={cx(css.av2Andou, pontos > 0 ? css.sobe : css.desce)}
      title={`Antes do jogo: ${pct(antes)}`}
    >
      {pontos > 0 ? "+" : "−"}
      {Math.abs(pontos)}
    </span>
  );
}

// Sem a linha do tempo do FotMob: os eventos que o servidor anotou (gols,
// intervalo, fim), com a chance de cada momento.
function Eventos({ jogo }: { jogo: JogoAoVivo }) {
  return (
    <ul className={css.avEventos}>
      {[...jogo.eventos].reverse().map((e, i) => (
        <li key={i}>
          <span className={css.quando}>{e.minuto || hora(e.quando)}</span>
          <span className={e.tipo.startsWith("gol") ? css.gol : undefined}>
            {e.texto} · {e.placar[0]}x{e.placar[1]}
          </span>
          <span className={css.numeros}>
            {e.tipo === "fim"
              ? ""
              : `+2.5 ${pct(e.chances.over_2_5 ?? 0)} · ambas ${pct(e.chances.btts ?? 0)}`}
          </span>
        </li>
      ))}
    </ul>
  );
}

function MercadoAoVivo({ jogo, chave }: { jogo: JogoAoVivo; chave: string }) {
  const p = jogo.passos[chave] ?? { chave, linha: chave, mercado: "" };
  const antes = jogo.antes[chave] ?? 0;
  const agora = jogo.agora[chave];
  const n = contagemDoPasso(p, jogo);
  const estado =
    jogo.fase === "antes" ? "esperando" : (jogo.conferencia[chave]?.estado ?? "sem_dado");
  const fim = jogo.fase === "fim";
  return (
    <LinhaDoPasso
      estado={estado}
      linha={p.linha}
      mercado={p.mercado}
      direita={
        <span className={css.av2Chance}>
          {agora === undefined ? (
            <b>–</b>
          ) : fim ? (
            <b>{agora ? "bateu" : "não"}</b>
          ) : (
            <b>{pct(agora)}</b>
          )}
          {!fim && agora !== undefined && jogo.fase !== "antes" && (
            <Andou antes={antes} agora={agora} />
          )}
        </span>
      }
    >
      {n !== null && <BarraDaLinha p={p} n={n} />}
    </LinhaDoPasso>
  );
}

export function CartaoAoVivo({ jogo }: { jogo: JogoAoVivo }) {
  const rolando = RODANDO.has(jogo.fase);
  const mercados = jogo.mercados ?? [];
  const a = jogo.agora;
  const [escudoCasa, escudoFora] = jogo.escudos ?? [null, null];
  const comPlacar = jogo.fase !== "antes";
  return (
    <article className={cx(cartaoCss.bt, cartaoCss[rolando ? "rolando" : jogo.fase])}>
      <header className={cartaoCss.btTopo}>
        <span className={cartaoCss.btBola} aria-hidden="true">
          ⚽
        </span>
        <b className={cartaoCss.btNome}>{jogo.liga}</b>
        <span className={cx(cartaoCss.btOdd, css.av2Relogio)}>
          <Relogio jogo={jogo} inicio={jogo.inicio} />
        </span>
      </header>

      <section className={cartaoCss.btJogo}>
        <button
          type="button"
          className={cartaoCss.btConfronto}
          onClick={() => abrirJogo(jogo.id)}
          title="Ver o jogo"
        >
          <span className={cx(cartaoCss.btTimes, css.av2Times)}>
            <span>
              <Brasao url={escudoCasa} nome={jogo.casa} />
              {jogo.casa}
            </span>
            <span>
              <Brasao url={escudoFora} nome={jogo.fora} />
              {jogo.fora}
            </span>
          </span>
          {comPlacar && (
            <span className={cx(cartaoCss.btGols, css.av2Gols)}>
              <b>{jogo.placar[0]}</b>
              <b>{jogo.placar[1]}</b>
            </span>
          )}
        </button>
        {jogo.placar_1t && (
          <div className={css.av2PrimeiroTempo}>
            1º tempo: {jogo.placar_1t[0]}x{jogo.placar_1t[1]}
          </div>
        )}
      </section>

      {rolando && (
        <section className={cx(cartaoCss.btJogo, css.av2Resumo)}>
          <div>
            <span>Gols até o fim</span>
            <b>{(a.gols_restantes ?? 0).toFixed(1).replace(".", ",")}</b>
          </div>
          <div>
            <span>Próximo gol</span>
            <b>
              {jogo.casa} {pct(a.proximo_gol_casa ?? 0)} · {jogo.fora}{" "}
              {pct(a.proximo_gol_fora ?? 0)}
            </b>
            <i>nenhum {pct(a.sem_mais_gols ?? 0)}</i>
          </div>
        </section>
      )}

      <section className={cartaoCss.btJogo}>
        <div className={cartaoCss.av2Titulo}>
          Mercados
          <i>
            {{
              antes: "os mais prováveis do jogo",
              fim: "os que o card mostrava com o jogo rolando",
            }[jogo.fase as string] ??
              "os mais prováveis agora · quanto andaram desde antes do jogo"}
          </i>
        </div>
        {mercados.length ? (
          <Passos>
            {mercados.map(c => (
              <MercadoAoVivo key={c} jogo={jogo} chave={c} />
            ))}
          </Passos>
        ) : (
          <p className={css.av2Vazio}>Nenhum mercado passa de 60% agora.</p>
        )}
      </section>

      {jogo.estatisticas && (
        <section className={cartaoCss.btJogo}>
          <Estatisticas e={jogo.estatisticas} />
        </section>
      )}
      {(!!jogo.lances?.length || !!jogo.eventos.length) && (
        <section className={cartaoCss.btJogo}>
          <div className={cartaoCss.av2Titulo}>Lances</div>
          {jogo.lances?.length ? (
            <LinhaDoTempo lances={jogo.lances} eventos={jogo.eventos} />
          ) : (
            <Eventos jogo={jogo} />
          )}
        </section>
      )}
      {jogo.fase === "fim" && (
        <footer className={cx(cartaoCss.btRodape, css.av2Rodape)}>
          <button type="button" className={css.avVerJogo} onClick={() => abrirJogo(jogo.id)}>
            ver o jogo completo ›
          </button>
        </footer>
      )}
    </article>
  );
}
