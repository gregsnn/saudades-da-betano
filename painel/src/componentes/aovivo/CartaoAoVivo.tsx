// O card de um jogo na aba Ao vivo, na mesma linguagem do card de bilhete:
// o campeonato e o relogio no topo; os escudos, os times e o placar; cada
// mercado como um passo - a linha em destaque e o mercado embaixo -, com a
// chance de agora e quanto ela andou desde antes do jogo. Os mercados mudam
// com o jogo (acompanhamento.mercados_do_card): os mais provaveis de agora,
// de gols a cartoes, escanteios, chutes, faltas e defesas; os numeros do
// FotMob e a linha do tempo dos lances.

import type { JogoAoVivo } from "../../api/tipos";
import { abrirJogo } from "../../navegacao";
import { umaParte } from "../../util/conferir";
import { hora, pct } from "../../util/numeros";
import { passo } from "../../util/passos";
import { Brasao, Relogio } from "../Brasao";
import { BarraDaLinha, contagemDoPasso } from "../Passo";
import { Estatisticas, LinhaDoTempo } from "./LancesAoVivo";

const RODANDO = new Set(["1t", "intervalo", "2t"]);

function Andou({ antes, agora }: { antes: number; agora: number }) {
  const pontos = Math.round((agora - antes) * 100);
  if (Math.abs(pontos) < 1) return <span className="av2-andou igual">=</span>;
  return (
    <span
      className={`av2-andou ${pontos > 0 ? "sobe" : "desce"}`}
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
    <ul className="av-eventos">
      {[...jogo.eventos].reverse().map((e, i) => (
        <li key={i}>
          <span className="quando">{e.minuto || hora(e.quando)}</span>
          <span className={e.tipo.startsWith("gol") ? "gol" : ""}>
            {e.texto} · {e.placar[0]}x{e.placar[1]}
          </span>
          <span className="numeros">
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
  const p = passo(chave, jogo.casa, jogo.fora);
  const antes = jogo.antes[chave] ?? 0;
  const agora = jogo.agora[chave];
  const n = contagemDoPasso(p, jogo);
  const estado = jogo.fase === "antes" ? "esperando" : umaParte(chave, jogo).estado;
  const fim = jogo.fase === "fim";
  return (
    <li className={`bt-passo ${estado}`}>
      <span className="bt-ponto" role="img" aria-label={estado} />
      <div className="bt-passo-texto">
        <b>{p.linha}</b>
        <span>{p.mercado}</span>
        {n !== null && <BarraDaLinha p={p} n={n} />}
      </div>
      <span className="av2-chance">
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
    </li>
  );
}

export function CartaoAoVivo({ jogo }: { jogo: JogoAoVivo }) {
  const rolando = RODANDO.has(jogo.fase);
  const mercados = jogo.mercados ?? [];
  const a = jogo.agora;
  const [escudoCasa, escudoFora] = jogo.escudos ?? [null, null];
  const comPlacar = jogo.fase !== "antes";
  return (
    <article className={`bt av2 ${rolando ? "rolando" : jogo.fase}`}>
      <header className="bt-topo">
        <span className="bt-bola" aria-hidden="true">
          ⚽
        </span>
        <b className="bt-nome">{jogo.liga}</b>
        <span className="bt-odd av2-relogio">
          <Relogio jogo={jogo} inicio={jogo.inicio} />
        </span>
      </header>

      <section className="bt-jogo">
        <button
          type="button"
          className="bt-confronto"
          onClick={() => abrirJogo(jogo.id)}
          title="Ver o jogo"
        >
          <span className="bt-times av2-times">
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
            <span className="bt-gols av2-gols">
              <b>{jogo.placar[0]}</b>
              <b>{jogo.placar[1]}</b>
            </span>
          )}
        </button>
        {jogo.placar_1t && (
          <div className="av2-primeiro-tempo">
            1º tempo: {jogo.placar_1t[0]}x{jogo.placar_1t[1]}
          </div>
        )}
      </section>

      {rolando && (
        <section className="bt-jogo av2-resumo">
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

      <section className="bt-jogo">
        <div className="av2-titulo">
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
          <ol className="bt-passos">
            {mercados.map(c => (
              <MercadoAoVivo key={c} jogo={jogo} chave={c} />
            ))}
          </ol>
        ) : (
          <p className="av2-vazio">Nenhum mercado passa de 60% agora.</p>
        )}
      </section>

      {jogo.estatisticas && (
        <section className="bt-jogo">
          <Estatisticas e={jogo.estatisticas} />
        </section>
      )}
      {(!!jogo.lances?.length || !!jogo.eventos.length) && (
        <section className="bt-jogo">
          <div className="av2-titulo">Lances</div>
          {jogo.lances?.length ? (
            <LinhaDoTempo lances={jogo.lances} eventos={jogo.eventos} />
          ) : (
            <Eventos jogo={jogo} />
          )}
        </section>
      )}
      {jogo.fase === "fim" && (
        <footer className="bt-rodape av2-rodape">
          <button type="button" className="av-ver-jogo" onClick={() => abrirJogo(jogo.id)}>
            ver o jogo completo ›
          </button>
        </footer>
      )}
    </article>
  );
}
