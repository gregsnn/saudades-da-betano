// O placar de todos os bilhetes conferidos e o que explica as falhas.

import type { Bilhetes } from "../../api/tipos";
import { num } from "../../util/numeros";
import css from "./bilhetes.module.css";

export function Placar({ r }: { r: Bilhetes["resumo"] }) {
  if (!r.conferidos) {
    return (
      <div className={css.blPlacar}>
        <p>
          {r.bilhetes
            ? `${r.bilhetes} ${r.bilhetes === 1 ? "bilhete esperando" : "bilhetes esperando"} os jogos.`
            : "Nenhum bilhete ainda. O pipeline monta os do dia sozinho depois das 6h."}
        </p>
      </div>
    );
  }
  // Em dinheiro da banca: o apostado nos decididos e o que voltou (0 no
  // arquivo de antes de 30/09/2026, ate o pipeline rodar de novo).
  const voltou = r.voltou ?? 0,
    apostado = r.apostado ?? 0,
    desvio = r.desvio_apostado ?? 0;
  const diferenca = voltou - apostado;
  const semDinheiro = r.apostado == null;
  // Dentro de um desvio para cada lado, a diferenca ainda e sorte.
  const leitura =
    Math.abs(diferenca) <= desvio
      ? "dentro do que a sorte explica"
      : diferenca > 0
        ? "acima do esperado: o modelo pode estar pessimista"
        : "abaixo do esperado: o modelo pode estar otimista";
  return (
    <div className={css.blPlacar}>
      <div className={css.blNumeros}>
        <div>
          <b>{semDinheiro ? "–" : num(voltou, 2)}</b>
          <span>
            de volta, de {semDinheiro ? "–" : num(apostado, 2)} apostados em {r.conferidos} bilhetes
          </span>
          {!semDinheiro && (
            <i>
              esperado {num(apostado, 2)} ± {num(desvio, 2)} · {leitura}
            </i>
          )}
        </div>
        <div>
          <b>{r.bateram}</b>
          <span>bilhetes bateram</span>
          <i>esperado {num(r.bateram_esperado)}</i>
        </div>
        <div>
          <b>
            {r.selecoes_bateram}/{r.selecoes}
          </b>
          <span>seleções bateram</span>
          <i>esperado {num(r.selecoes_esperado)}</i>
        </div>
      </div>
      <p className={css.blExplica}>
        Cada bilhete aposta uma fração da banca do dia; a aposta sai da banca na hora em que o
        bilhete entra. Se bate, volta a aposta ÷ a chance combinada (1 numa múltipla de 10% devolve
        10). Se as chances do modelo estiverem certas, cada bilhete devolve em média o que foi
        apostado, então o que volta tende ao total apostado.
      </p>
    </div>
  );
}

// Das selecoes que falharam, quantas foram azar e quantas leitura errada
// (pelo xG do jogo): somado por meses, e o que separa zebra de calculo errado.
export function Falhas({ f }: { f: Bilhetes["resumo"]["falhas"] }) {
  if (!f) return null;
  const total = f.azar + f.leitura + f.indefinido + f.sem_xg;
  if (!total) return null;
  return (
    <p className={css.blFalhas}>
      Das {total} seleções que falharam: <b className={css.blAzar}>{f.azar} azar</b> (o xG deu razão
      ao modelo), <b className={css.blLeitura}>{f.leitura} leitura errada</b> (o jogo foi outro),{" "}
      {f.indefinido} equilibradas e {f.sem_xg} sem xG para dizer.
    </p>
  );
}
