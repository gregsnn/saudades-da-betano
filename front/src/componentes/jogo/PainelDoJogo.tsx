// O painel do jogo escolhido: o resumo (CabecaDoJogo) e, embaixo, o jogo
// inteiro (Corpo), que a aba busca so quando o jogo e escolhido. Em tela
// larga fica ao lado da lista; no celular abre por cima dela, com o botao de
// voltar.

import type { Jogo, JogoDaLista } from "../../api/tipos";
import { Carregando } from "../basicos";
import { EsqueletoDoCorpo } from "../Esqueletos";
import { CabecaDoJogo } from "./CabecaDoJogo";
import { Corpo } from "./Corpo";
import css from "./Lista.module.css";

export function PainelDoJogo({
  j,
  inteiro,
  erro,
  aoFechar,
}: {
  j: JogoDaLista;
  inteiro?: Jogo;
  erro?: Error | null;
  aoFechar: () => void;
}) {
  return (
    <div className={css.painel}>
      <button type="button" className={css.voltar} onClick={aoFechar}>
        ‹ Voltar à lista
      </button>
      <CabecaDoJogo j={j} />
      {erro ? <Carregando erro={erro} /> : !inteiro ? <EsqueletoDoCorpo /> : <Corpo j={inteiro} />}
    </div>
  );
}
