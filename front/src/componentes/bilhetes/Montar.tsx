// As pecas de montar o proprio bilhete (abas/MontarBilhete.tsx): o jogo que
// abre nos palpites dele, o bilhete com a conta, e o apagar no card. As
// chances e as recusas vem prontas do servidor (modelo/bilhetes/a_mao.py).

import { type ReactNode, useId, useState } from "react";
import type { JogoDaLista, PalpitesDoJogo, PreviaDoBilhete } from "../../api/tipos";
import controlesCss from "../../ui/controles.module.css";
import { cx } from "../../ui/cx";
import linhaCss from "../../ui/linha.module.css";
import { rotuloDoDia } from "../../util/bilhetes";
import { num, pct, quando } from "../../util/numeros";
import css from "./Montar.module.css";

export interface Escolha {
  fixture_id: number;
  chave: string;
  rotulo: string;
  jogo: string;
}

export function JogoParaMontar({
  j,
  aberto,
  escolhidos,
  aoAbrir,
  children,
}: {
  j: JogoDaLista;
  aberto: boolean;
  escolhidos: number;
  aoAbrir: () => void;
  children: ReactNode;
}) {
  return (
    <div>
      <button
        type="button"
        className={cx(linhaCss.base, css.jogo, aberto ? linhaCss.ativa : undefined)}
        aria-expanded={aberto}
        onClick={aoAbrir}
      >
        <b>
          {j.home_short} x {j.away_short}
          <span>
            {quando(j.utc_date)} · {j.league}
          </span>
        </b>
        {escolhidos > 0 && <i>{escolhidos === 1 ? "1 palpite" : `${escolhidos} palpites`}</i>}
      </button>
      {aberto && children}
    </div>
  );
}

export function Palpites({
  p,
  escolhidas,
  aoTocar,
}: {
  p: PalpitesDoJogo;
  escolhidas: string[];
  aoTocar: (chave: string, rotulo: string) => void;
}) {
  return (
    <div className={css.palpites}>
      {p.grupos
        .filter(g => g.opcoes.length)
        .map(g => (
          <fieldset key={g.titulo}>
            <legend>{g.titulo}</legend>
            <div className={css.opcoes}>
              {g.opcoes.map(o => (
                <button
                  type="button"
                  key={o.chave}
                  className={css.opcao}
                  aria-pressed={escolhidas.includes(o.chave)}
                  onClick={() => aoTocar(o.chave, o.rotulo)}
                >
                  {o.rotulo} <b>{pct(o.chance)}</b>
                </button>
              ))}
            </div>
          </fieldset>
        ))}
    </div>
  );
}

export function MeuBilhete({
  escolhas,
  previa,
  erro,
  guardando,
  aoTirar,
  aoGuardar,
}: {
  escolhas: Escolha[];
  previa: PreviaDoBilhete | undefined;
  erro: string | undefined;
  guardando: boolean;
  aoTirar: (e: Escolha) => void;
  aoGuardar: (nome: string) => void;
}) {
  const [nome, setNome] = useState("");
  const campo = useId();
  return (
    <form
      id="meu-bilhete"
      className={css.bilhete}
      aria-label="Seu bilhete"
      onSubmit={e => {
        e.preventDefault();
        aoGuardar(nome);
      }}
    >
      <h2>Seu bilhete</h2>
      {escolhas.length ? (
        <ul className={css.escolhidos}>
          {escolhas.map(e => (
            <li key={`${e.fixture_id}:${e.chave}`}>
              <b>
                {e.rotulo}
                <span>{e.jogo}</span>
              </b>
              <button
                type="button"
                className={controlesCss.chip}
                aria-label={`Tirar ${e.rotulo}, ${e.jogo}`}
                onClick={() => aoTirar(e)}
              >
                Tirar
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p>Abra um jogo e toque nos palpites que você quer. São pelo menos 3 jogos.</p>
      )}
      <div role="status">
        {erro ? (
          <p className={css.erro}>{erro}</p>
        ) : (
          previa && (
            <>
              <div className={css.conta}>
                <span>
                  Chance de bater <b>{num(previa.chance * 100)}%</b>
                </span>
                <span>
                  Deveria pagar <b>{num(previa.cotacao, 2)}</b>
                </span>
              </div>
              {previa.falta && <p>{previa.falta}</p>}
              <p>Dia do bilhete: {rotuloDoDia(previa.dia)}</p>
            </>
          )
        )}
      </div>
      <label htmlFor={campo}>
        Nome, se quiser
        <input
          id={campo}
          className={css.nome}
          value={nome}
          maxLength={60}
          autoComplete="off"
          placeholder="Meu bilhete"
          onChange={e => setNome(e.currentTarget.value)}
        />
      </label>
      <button
        type="submit"
        className={css.guardar}
        disabled={!previa || !!previa.falta || !!erro || guardando}
      >
        {guardando ? "Guardando…" : "Guardar bilhete"}
      </button>
    </form>
  );
}

// No celular o bilhete fica depois dos jogos: a barra leva ate ele.
export function BarraDoBilhete({ quantos }: { quantos: number }) {
  return (
    <button
      type="button"
      className={css.barra}
      onClick={() => document.getElementById("meu-bilhete")?.scrollIntoView()}
    >
      Ver o bilhete ({quantos === 1 ? "1 palpite" : `${quantos} palpites`})
    </button>
  );
}

export function ApagarBilhete({
  apagando,
  erro,
  aoApagar,
}: {
  apagando: boolean;
  erro: string | undefined;
  aoApagar: () => void;
}) {
  const [certeza, setCerteza] = useState(false);
  return (
    <div className={css.apagar}>
      {certeza ? (
        <>
          <span>Apagar de vez?</span>
          <button
            type="button"
            className={controlesCss.chip}
            disabled={apagando}
            onClick={aoApagar}
          >
            Sim, apagar
          </button>
          <button type="button" className={controlesCss.chip} onClick={() => setCerteza(false)}>
            Não
          </button>
        </>
      ) : (
        <button type="button" className={controlesCss.chip} onClick={() => setCerteza(true)}>
          Apagar este bilhete
        </button>
      )}
      {erro && <span role="alert">{erro}</span>}
    </div>
  );
}

export { css as montarCss };
