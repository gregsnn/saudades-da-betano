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

import { useState } from "react";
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
import { Brasao, Relogio } from "../../ui/Brasao";
import cartaoCss from "../../ui/cartao.module.css";
import { cx } from "../../ui/cx";
import { BarraDaLinha, contagemDoPasso, LinhaDoPasso, Passos } from "../../ui/Passo";
import { comNomes, type EstadosAoVivo, estadoDe } from "../../util/bilhetes";
import type { ComoFoi } from "../../util/compartilhar";
import { num, pct } from "../../util/numeros";
import { FotoDoBilhete } from "./FotoDoBilhete";

export type JogosPrevistos = Map<number, JogoDaLista>;
export type JogosAoVivo = Map<number, JogoAoVivo>;

// O estado de cada passo: a conferencia oficial da selecao, quando ja veio;
// senao, a provisoria pelo ao vivo; senao, esperando.
// (A provisoria vem pronta do servidor: jogo.conferencia.)
type EstadoDoPasso = Avaliacao["estado"] | "esperando" | "anulada";

function estadoDoPasso(s: Selecao, p: Passo, jogo?: JogoAoVivo): EstadoDoPasso {
  if (s.situacao === "anulada") return "anulada";
  if (s.situacao === "bateu") return "bateu";
  // Cancelado ou adiado no ao vivo: antes da conferencia oficial ja nao vale.
  if (jogo?.fase === "adiado") return "anulada";
  const av = jogo?.conferencia[p.chave];
  if (av) return av.estado;
  return s.situacao === "nao_bateu" ? "caiu" : "esperando";
}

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
    <section className={cx(cartaoCss.btJogo, cartaoCss[s.situacao])}>
      <button
        type="button"
        className={cartaoCss.btConfronto}
        onClick={() => abrirJogo(s.fixture_id)}
        title="Ver o jogo"
      >
        <span className={cartaoCss.btTimes}>
          <span>
            <Brasao url={escudoCasa} nome={casa} paraFoto={limpo} />
            {casa}
          </span>
          <span>
            <Brasao url={escudoFora} nome={fora} paraFoto={limpo} />
            {fora}
          </span>
        </span>
        <span className={cartaoCss.btPlacar}>
          <Relogio jogo={jogo} inicio={s.inicio} encerrado={!!s.placar_final} />
          {placar && (
            <span className={cartaoCss.btGols}>
              <b>{placar[0]}</b>
              <b>{placar[1]}</b>
            </span>
          )}
        </span>
      </button>
      {s.roteiro && <div className={cartaoCss.btRoteiro}>{s.roteiro}</div>}
      <Passos>
        {lista.map(p => (
          <PassoDoBilhete key={p.chave} s={s} p={p} jogo={jogo} />
        ))}
      </Passos>
      <div className={cartaoCss.btRodapeJogo}>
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
      {s.motivo && (
        <p className={cx(cartaoCss.btMotivo, cartaoCss[s.motivo_tipo ?? ""])}>{s.motivo}</p>
      )}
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

export function CartaoDoBilhete({
  b,
  jogos,
  estados,
  previstos,
  limpo = false,
}: {
  b: Bilhete;
  jogos: JogosAoVivo;
  estados: EstadosAoVivo;
  previstos: JogosPrevistos;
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
    <article
      className={cx(
        cartaoCss.bt,
        cartaoCss[classe],
        estado.fase === "rolando" ? cartaoCss.rolando : undefined,
      )}
    >
      <header className={cartaoCss.btTopo}>
        <span className={cartaoCss.btBola} aria-hidden="true">
          ⚽
        </span>
        <b className={cartaoCss.btNome} title={b.estrategia ?? b.nome}>
          {b.titulo ?? b.estrategia ?? b.nome}
        </b>
        {b.chance != null && (
          <span className={cx(cartaoCss.btTipo, cartaoCss[b.nivel])}>
            {b.forma}
            {" · "}
            {b.nivel}
          </span>
        )}
        {limpo
          ? b.chance != null && <span className={cartaoCss.btOdd}>{pct(b.chance)}</span>
          : paga && (
              <span className={cartaoCss.btOdd} title="Quanto paga: 1 ÷ a chance">
                {num(paga, 2)}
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
        <footer className={cartaoCss.btRodape}>
          <div>
            <span>Aposta</span>
            <b>{b.aposta != null ? num(b.aposta, 2) : "–"}</b>
          </div>
          <div>
            <span>Volta se bater</span>
            <b>{paga && b.aposta != null ? num(b.aposta * paga, 2) : "–"}</b>
          </div>
          <div className={cx(cartaoCss.btSituacao, cartaoCss[classe])}>
            <span>{situacao}</span>
            <b>{movimentoNaTela(b, provisorio, paga)}</b>
          </div>
        </footer>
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
