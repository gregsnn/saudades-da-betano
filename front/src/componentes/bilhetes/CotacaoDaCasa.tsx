// A cotacao da casa no card do bilhete: a pessoa digita quanto a casa paga e
// o servidor diz se paga bem ou mal e quanto volta a cada R$ 100
// (modelo/bilhetes/cotacao.py). Sem odd de mercado para conferir, o aviso vem
// antes de digitar, e o veredito sai sem a cor de certeza.

import { useId } from "react";
import type { CotacaoDaCasa as Comparacao } from "../../api/tipos";
import { cx } from "../../ui/cx";
import { num, quando } from "../../util/numeros";
import css from "./CotacaoDaCasa.module.css";

function Minima({ c }: { c: Comparacao }) {
  if (c.minima == null) return null;
  return (
    <span>
      {c.conferido ? "Abaixo de" : "Pela conta do app, abaixo de"} <b>{num(c.minima, 2)}</b>, paga
      mal
    </span>
  );
}

function Veredito({ c }: { c: Comparacao }) {
  return (
    <>
      <b className={cx(css.frase, c.conferido ? css[c.veredito ?? ""] : undefined)}>{c.frase}</b>
      <span>
        A cada R$ 100, {c.conferido ? "voltam" : "voltariam"} em média R$ {num(c.retorno ?? 0, 2)}
      </span>
    </>
  );
}

function Resposta({ c, falhou, texto, cotacao }: Omit<Props, "aoMudar">) {
  if (texto.trim() && cotacao === null) return <span>Digite um número maior que 1, como 1,85</span>;
  if (falhou) return <span>Não deu para comparar agora</span>;
  if (!c) return null;
  if (cotacao === null) return <Minima c={c} />;
  // A resposta ainda e a da cotacao anterior: nada, ate a nova chegar.
  return c.cotacao === cotacao ? <Veredito c={c} /> : null;
}

interface Props {
  c: Comparacao | undefined;
  falhou: boolean;
  texto: string;
  cotacao: number | null;
  aoMudar: (texto: string) => void;
}

export function CotacaoDaCasa({ aoMudar, ...resto }: Props) {
  const campo = useId();
  const { c, texto } = resto;
  if (c && !c.comparavel) return c.aviso ? <p className={css.so}>{c.aviso}</p> : null;
  return (
    <section className={css.caixa} aria-label="Cotação da casa">
      <div className={css.linha}>
        <label htmlFor={campo}>Quanto a sua casa paga?</label>
        <input
          id={campo}
          className={css.campo}
          type="text"
          inputMode="decimal"
          autoComplete="off"
          placeholder="1,85"
          value={texto}
          onChange={e => aoMudar(e.currentTarget.value)}
        />
        <div className={css.resposta} role="status">
          <Resposta {...resto} />
        </div>
      </div>
      {c?.aviso && <p className={css.aviso}>{c.aviso}</p>}
      {c?.casas != null && c.visto_em && (
        <p className={css.fonte}>
          Conferido com a média das odds de {c.casas} {c.casas === 1 ? "casa" : "casas"}, lida{" "}
          {quando(c.visto_em)}
        </p>
      )}
    </section>
  );
}
