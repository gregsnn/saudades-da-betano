// As pecas do jogo da aba Ao vivo, usadas na linha da lista e no painel do
// jogo: cada mercado como um passo - a linha em destaque e o mercado embaixo -,
// com a chance de agora e quanto ela andou desde antes do jogo, e a lista dos
// eventos que o servidor anotou. Os mercados mudam com o jogo
// (acompanhamento.mercados_do_card): os mais provaveis de agora, de gols a
// cartoes, escanteios, chutes, faltas e defesas.

import type { JogoAoVivo } from "../../api/tipos";
import { cx } from "../../ui/cx";
import { BarraDaLinha, contagemDoPasso, LinhaDoPasso, NOME_DO_ESTADO } from "../../ui/Passo";
import { hora, pct } from "../../util/numeros";
import css from "./CartaoAoVivo.module.css";

export function Andou({ antes, agora }: { antes: number; agora: number }) {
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

// Sem a linha do tempo da BSD: os eventos que o servidor anotou (gols,
// intervalo, fim), com a chance de cada momento.
export function Eventos({ jogo }: { jogo: JogoAoVivo }) {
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

export function MercadoAoVivo({ jogo, chave }: { jogo: JogoAoVivo; chave: string }) {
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
      mercado={
        jogo.rolando && NOME_DO_ESTADO[estado]
          ? `${p.mercado} · ${NOME_DO_ESTADO[estado]}`
          : p.mercado
      }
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
