// O card de um bilhete, do jeito que um site de apostas mostra um "criar
// aposta": o nome e quanto paga no topo; cada jogo com os escudos, os times
// um embaixo do outro e o placar ao vivo; cada condicao como um passo da
// linha do tempo - a linha em destaque ("Menos de 4.5") e o mercado embaixo
// ("Total de gols") -, com o estado de cada passo e a contagem ao vivo ao
// lado; e, no rodape, os pontos e quanto volta se bater.
//
// `limpo` (05/10/2026): a versao da foto para compartilhar
// (FotoDoBilhete.tsx) - sem aposta, retorno nem odd, que sao da banca de
// teste; so as selecoes, a chance e a situacao.

import { type ReactNode, useState } from "react";
import type {
  Bilhete,
  EstadoDoBilhete,
  JogoAoVivo,
  JogoDaLista,
  Passo,
  Selecao,
} from "../../api/tipos";
import { abrirJogo } from "../../navegacao";
import { Brasao, Relogio } from "../../ui/Brasao";
import cartaoCss from "../../ui/cartao.module.css";
import { cx } from "../../ui/cx";
import { BarraDaLinha, contagemDoPasso, LinhaDoPasso, Passos } from "../../ui/Passo";
import { comNomes, type EstadosAoVivo, estadoDe, estadoDoPasso } from "../../util/bilhetes";
import type { ComoFoi } from "../../util/compartilhar";
import { num, pct } from "../../util/numeros";
import css from "./CartaoDoBilhete.module.css";
import { EstadoDaPerna } from "./EstadoDaPerna";
import { FotoDoBilhete } from "./FotoDoBilhete";
import { RodapeDoBilhete } from "./RodapeDoBilhete";

export type JogosPrevistos = Map<number, JogoDaLista>;
export type JogosAoVivo = Map<number, JogoAoVivo>;

function PassoDoBilhete({ s, p, jogo }: { s: Selecao; p: Passo; jogo?: JogoAoVivo }) {
  const estado = estadoDoPasso(s, p, jogo);
  const n = contagemDoPasso(p, jogo);
  return (
    <LinhaDoPasso estado={estado} linha={p.linha} mercado={p.mercado}>
      {n !== null && <BarraDaLinha p={p} n={n} />}
    </LinhaDoPasso>
  );
}

function JogoDoBilhete({
  s,
  jogo,
  previsto,
  limpo,
}: {
  s: Selecao;
  jogo?: JogoAoVivo;
  previsto?: JogoDaLista;
  limpo: boolean;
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
    <section className={cx(css.perna, cartaoCss[s.situacao])}>
      <span className={css.escudos}>
        <Brasao url={escudoCasa} nome={casa} paraFoto={limpo} />
        <Brasao url={escudoFora} nome={fora} paraFoto={limpo} />
      </span>
      <div className={css.centro}>
        {s.roteiro && <div className={cartaoCss.btRoteiro}>{s.roteiro}</div>}
        <Passos>
          {lista.map(p => (
            <PassoDoBilhete key={p.chave} s={s} p={p} jogo={jogo} />
          ))}
        </Passos>
        <button
          type="button"
          className={css.jogo}
          onClick={() => abrirJogo(s.fixture_id)}
          title="Ver o jogo"
        >
          {casa} x {fora}
        </button>
        <span className={css.meta}>
          {s.liga && <span>{s.liga}</span>}
          <Relogio jogo={jogo} inicio={s.inicio} encerrado={!!s.placar_final} />
          {placar && (
            <b>
              {placar[0]}x{placar[1]}
            </b>
          )}
          {s.ao_vivo && (
            <span>
              montado aos {s.ao_vivo.minuto}', {s.ao_vivo.placar[0]}x{s.ao_vivo.placar[1]}
            </span>
          )}
        </span>
        {s.motivo && (
          <p className={cx(cartaoCss.btMotivo, cartaoCss[s.motivo_tipo ?? ""])}>{s.motivo}</p>
        )}
      </div>
      <div className={css.lado}>
        <b>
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
        </b>
        {!limpo && s.odd_final != null && (
          <span className={css.oddFinal}>odd final {pct(s.odd_final)}</span>
        )}
        <EstadoDaPerna s={s} passos={lista} jogo={jogo} />
      </div>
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
  // Anulado (jogo cancelado ou adiado): nem ganha nem perde, a aposta volta.
  if (b.situacao === "anulado" || provisorio === "anulado") return "aposta volta";
  if (b.movimento != null) return sinal(b.movimento);
  if (provisorio && b.aposta != null) {
    const vai = provisorio === "bateu" && paga ? b.aposta * paga - b.aposta : -b.aposta;
    return `${sinal(vai)} (provisório)`;
  }
  // Em jogo: a aposta ja saiu da banca (modelo/bilhetes/banca.py).
  return b.aposta != null ? `−${num(b.aposta, 2)} em jogo` : "em jogo";
}

// O que o botao de compartilhar diz depois da foto.
const DEPOIS_DA_FOTO: Record<ComoFoi | "falhou", string> = {
  compartilhada: "Compartilhada",
  copiada: "Imagem copiada",
  baixada: "Imagem baixada",
  cancelada: "",
  falhou: "Não deu para gerar a foto",
};

// biome-ignore lint/complexity/noExcessiveCognitiveComplexity: 31 em 08/10/2026 (limite 20); a Faxina propoe quebrar em pecas.
export function CartaoDoBilhete({
  b,
  jogos,
  estados,
  previstos,
  cotacao,
  limpo = false,
}: {
  b: Bilhete;
  jogos: JogosAoVivo;
  estados: EstadosAoVivo;
  previstos: JogosPrevistos;
  // A comparacao com o que a casa paga (CotacaoDaCasa); a foto vai sem.
  cotacao?: ReactNode;
  limpo?: boolean;
}) {
  const [fotografando, setFotografando] = useState(false);
  const [aviso, setAviso] = useState("");
  const terminar = (como: ComoFoi | "falhou") => {
    setFotografando(false);
    setAviso(DEPOIS_DA_FOTO[como]);
    setTimeout(() => setAviso(""), 2500);
  };
  const estado = estadoDe(b, estados);
  const provisorio = estado.provisorio;
  const classe = provisorio
    ? { bateu: "bateu", caiu: "nao_bateu", anulado: "anulado" }[provisorio]
    : b.situacao;
  // Todos os jogos ja acabaram e falta so a conferencia (um numero que o ao
  // vivo nao tem, o pipeline ainda nao rodou): "em andamento" com o jogo em
  // "Fim" confundia, ainda mais na foto (05/10/2026).
  const jogosAcabaram = b.selecoes.every(
    s => s.situacao !== "aguardando" || !!s.placar_final || jogos.get(s.fixture_id)?.fase === "fim",
  );
  const situacao = provisorio
    ? `${{ bateu: "Bateu", caiu: "Caiu", anulado: "Anulado" }[provisorio]} (provisório)`
    : b.situacao === "aguardando" && jogosAcabaram
      ? "Aguardando conferência"
      : b.situacao === "aguardando" && estado.fase === "rolando"
        ? "Em andamento"
        : { aguardando: "Aguardando", bateu: "Bateu", nao_bateu: "Não bateu", anulado: "Anulado" }[
            b.situacao
          ];
  const paga = b.chance ? 1 / b.chance : null;
  return (
    <article className={cx(cartaoCss.bt, cartaoCss[classe])}>
      <header className={css.topo}>
        <b className={css.titulo} title={b.estrategia ?? b.nome}>
          {b.titulo ?? b.estrategia ?? b.nome}
        </b>
        {b.chance != null && (
          <span className={cx(cartaoCss.btTipo, cartaoCss[b.nivel])}>
            {b.forma}
            {" · "}
            {b.nivel}
          </span>
        )}
        <span className={css.direita}>
          {limpo ? (
            b.chance != null && <span className={css.estado}>{pct(b.chance)}</span>
          ) : (
            <span
              className={cx(
                css.estado,
                classe === "bateu" ? css.bateu : classe === "nao_bateu" ? css.caiu : undefined,
              )}
            >
              {situacao}
            </span>
          )}
          {!limpo && (
            <button
              type="button"
              className={cartaoCss.btCompartilhar}
              onClick={() => setFotografando(true)}
              disabled={fotografando}
              aria-label="Compartilhar a foto do bilhete"
              title="Compartilhar a foto do bilhete"
            >
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M12 3v12M7 8l5-5 5 5M5 14v5a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-5" />
              </svg>
            </button>
          )}
        </span>
      </header>
      {aviso && (
        <div className={cartaoCss.btAvisoDaFoto} role="status">
          {aviso}
        </div>
      )}
      {b.selecoes.map((s, i) => (
        <JogoDoBilhete
          key={i}
          s={s}
          jogo={jogos.get(s.fixture_id)}
          previsto={previstos.get(s.fixture_id)}
          limpo={limpo}
        />
      ))}
      {cotacao}
      {limpo ? (
        <footer
          className={cx(
            cartaoCss.btRodapeDaFoto,
            cartaoCss[classe],
            estado.fase === "rolando" ? cartaoCss.rolando : undefined,
          )}
        >
          <b>{estado.fase === "esperando" ? "A começar" : situacao}</b>
          <span>
            {b.selecoes.length} {b.selecoes.length === 1 ? "jogo" : "jogos"}
          </span>
        </footer>
      ) : (
        <RodapeDoBilhete
          b={b}
          jogos={jogos}
          classe={classe}
          movimento={movimentoNaTela(b, provisorio, paga)}
          paga={paga}
        />
      )}
      {fotografando && (
        <FotoDoBilhete
          b={b}
          jogos={jogos}
          estados={estados}
          previstos={previstos}
          aoTerminar={terminar}
        />
      )}
    </article>
  );
}
