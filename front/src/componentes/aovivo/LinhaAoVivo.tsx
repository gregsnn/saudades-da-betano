// Um jogo na lista do Ao vivo: uma linha compacta - o relogio, os dois times
// com o placar e o mercado mais provavel de agora (com quanto andou desde
// antes do jogo). Clicar escolhe o jogo (o painel ao lado mostra o resto).

import type { JogoAoVivo } from "../../api/tipos";
import { Brasao, Relogio } from "../../ui/Brasao";
import { cx } from "../../ui/cx";
import linha from "../../ui/linha.module.css";
import { pct } from "../../util/numeros";
import css from "./LinhaAoVivo.module.css";
import { Andou } from "./PartesAoVivo";

export const RODANDO = new Set(["1t", "intervalo", "2t"]);

function MercadoEmDestaque({ jogo }: { jogo: JogoAoVivo }) {
  const chave = jogo.mercados?.[0];
  if (!chave) return <i className={css.semMercado}>nenhum mercado passa de 60%</i>;
  const p = jogo.passos[chave];
  const agora = jogo.agora[chave];
  const antes = jogo.antes[chave] ?? 0;
  const fim = jogo.fase === "fim";
  return (
    <>
      <span className={css.mercadoNome}>
        <b>{p?.linha ?? chave}</b>
        <i>{p?.mercado}</i>
      </span>
      <span className={css.mercadoChance}>
        <b>{agora === undefined ? "–" : fim ? (agora ? "bateu" : "não") : pct(agora)}</b>
        {!fim && agora !== undefined && jogo.fase !== "antes" && (
          <Andou antes={antes} agora={agora} />
        )}
      </span>
    </>
  );
}

export function LinhaAoVivo({
  jogo,
  ativa,
  aoEscolher,
}: {
  jogo: JogoAoVivo;
  ativa: boolean;
  aoEscolher: () => void;
}) {
  const rolando = RODANDO.has(jogo.fase);
  const comPlacar = jogo.fase !== "antes";
  const [escudoCasa, escudoFora] = jogo.escudos ?? [null, null];
  return (
    <button
      type="button"
      className={cx(linha.base, css.linha, ativa ? linha.ativa : undefined)}
      aria-pressed={ativa}
      onClick={aoEscolher}
    >
      <span className={cx(css.relogio, rolando ? css.rolando : undefined)}>
        <Relogio jogo={jogo} inicio={jogo.inicio} />
      </span>
      <span className={css.times}>
        <span className={css.time}>
          <Brasao url={escudoCasa} nome={jogo.casa} />
          <span className={css.nome}>{jogo.casa}</span>
          {comPlacar && <b className={css.gol}>{jogo.placar[0]}</b>}
        </span>
        <span className={css.time}>
          <Brasao url={escudoFora} nome={jogo.fora} />
          <span className={css.nome}>{jogo.fora}</span>
          {comPlacar && <b className={css.gol}>{jogo.placar[1]}</b>}
        </span>
      </span>
      <span className={css.mercado}>
        <MercadoEmDestaque jogo={jogo} />
      </span>
    </button>
  );
}
