// O painel do jogo escolhido na aba Ao vivo: o placar com os dois times e,
// em abas, o que o modelo acha agora (as chances e o proximo gol), os numeros
// do jogo e os lances. Em tela larga fica ao lado da lista; no celular abre
// por cima dela, com o botao de voltar.

import { useState } from "react";
import type { JogoAoVivo } from "../../api/tipos";
import { abrirJogo } from "../../navegacao";
import { Brasao, Relogio } from "../../ui/Brasao";
import cartaoCss from "../../ui/cartao.module.css";
import { cx } from "../../ui/cx";
import { Passos } from "../../ui/Passo";
import { num, pct } from "../../util/numeros";
import listaCss from "../jogo/Lista.module.css";
import avCss from "./CartaoAoVivo.module.css";
import { Estatisticas, LinhaDoTempo } from "./LancesAoVivo";
import css from "./LinhaAoVivo.module.css";
import { Eventos, MercadoAoVivo } from "./PartesAoVivo";

type Aba = "chances" | "numeros" | "lances";

function Chances({ jogo }: { jogo: JogoAoVivo }) {
  const rolando = jogo.rolando;
  const mercados = jogo.mercados ?? [];
  // Com o jogo rolando, o que ja bateu sai da lista dos "mais provaveis
  // agora" (07/10/2026: "Benin marca 100%" aparecia no meio deles) e fica
  // num bloco proprio embaixo. O estado vem pronto do servidor.
  const jaBateu = (c: string) => rolando && jogo.conferencia[c]?.estado === "bateu";
  const abertos = mercados.filter(c => !jaBateu(c));
  const batidos = mercados.filter(jaBateu);
  const a = jogo.agora;
  return (
    <>
      {rolando && (
        <section className={cx(cartaoCss.btJogo, avCss.av2Resumo)}>
          <div>
            <span>Gols até o fim</span>
            <b>{num(a.gols_restantes ?? 0, 1)}</b>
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
        {abertos.length ? (
          <Passos>
            {abertos.map(c => (
              <MercadoAoVivo key={c} jogo={jogo} chave={c} />
            ))}
          </Passos>
        ) : (
          <p className={css.vazio}>Nenhum mercado em aberto passa de 60% agora.</p>
        )}
      </section>
      {batidos.length > 0 && (
        <section className={cartaoCss.btJogo}>
          <div className={cartaoCss.av2Titulo}>
            Já bateram
            <i>decididos com o jogo ainda rolando</i>
          </div>
          <Passos>
            {batidos.map(c => (
              <MercadoAoVivo key={c} jogo={jogo} chave={c} />
            ))}
          </Passos>
        </section>
      )}
    </>
  );
}

export function PainelAoVivo({ jogo, aoFechar }: { jogo: JogoAoVivo; aoFechar: () => void }) {
  const [aba, setAba] = useState<Aba>("chances");
  const comPlacar = jogo.fase !== "antes";
  const [escudoCasa, escudoFora] = jogo.escudos ?? [null, null];
  const temLances = !!jogo.lances?.length || !!jogo.eventos.length;
  const abas: [Aba, string][] = [["chances", "Chances"]];
  // Estatisticas vazias ({}): a fonte nao traz numeros deste jogo; a aba em
  // branco so confundia (12/10/2026: 6 jogos).
  const temNumeros = Object.keys(jogo.estatisticas ?? {}).some(k => k !== "por_tempo");
  if (temNumeros) abas.push(["numeros", "Números"]);
  if (temLances) abas.push(["lances", "Lances"]);
  // O jogo trocado (ou a aba que sumiu): volta as chances.
  const ativa = abas.some(([id]) => id === aba) ? aba : "chances";

  return (
    <div className={listaCss.painel}>
      <button type="button" className={listaCss.voltar} onClick={aoFechar}>
        ‹ Voltar à lista
      </button>
      <div className={css.cabeca}>
        <div className={css.cabecaTopo}>
          <span className={css.liga}>{jogo.liga}</span>
          <span className={css.relogioGrande}>
            <Relogio jogo={jogo} inicio={jogo.inicio} />
          </span>
        </div>
        <div className={css.confronto}>
          <div className={css.lado}>
            <Brasao grande url={escudoCasa} nome={jogo.casa} />
            <b>{jogo.casa}</b>
          </div>
          <div className={css.placar}>
            {comPlacar ? (
              <>
                <b>{jogo.placar[0]}</b>
                <i>–</i>
                <b>{jogo.placar[1]}</b>
              </>
            ) : (
              <i>x</i>
            )}
          </div>
          <div className={css.lado}>
            <Brasao grande url={escudoFora} nome={jogo.fora} />
            <b>{jogo.fora}</b>
          </div>
        </div>
        {jogo.placar_1t && (
          <div className={css.primeiroTempo}>
            1º tempo: {jogo.placar_1t[0]}x{jogo.placar_1t[1]}
          </div>
        )}
      </div>

      {abas.length > 1 && (
        <div className={css.abas} role="tablist">
          {abas.map(([id, nome]) => (
            <button
              type="button"
              key={id}
              role="tab"
              aria-selected={ativa === id}
              className={cx(css.aba, ativa === id ? css.on : undefined)}
              onClick={() => setAba(id)}
            >
              {nome}
            </button>
          ))}
        </div>
      )}

      <div className={css.conteudo}>
        {ativa === "chances" && <Chances jogo={jogo} />}
        {ativa === "numeros" && temNumeros && jogo.estatisticas && (
          <section className={cartaoCss.btJogo}>
            <Estatisticas e={jogo.estatisticas} />
          </section>
        )}
        {ativa === "lances" && (
          <section className={cartaoCss.btJogo}>
            {jogo.lances?.length ? (
              <LinhaDoTempo lances={jogo.lances} eventos={jogo.eventos} />
            ) : (
              <Eventos jogo={jogo} />
            )}
          </section>
        )}
      </div>

      <button type="button" className={css.verJogo} onClick={() => abrirJogo(jogo.id)}>
        ver o jogo completo ›
      </button>
    </div>
  );
}
