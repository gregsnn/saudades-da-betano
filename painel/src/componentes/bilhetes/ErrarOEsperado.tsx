import type { Bilhetes } from "../../api/tipos";
import { GraficoDeCalibracao } from "../GraficoDeCalibracao";
import css from "./bilhetes.module.css";

// O placar de "errar so o esperado": cada selecao de cada bilhete, por
// faixa de chance - o que o sistema disse contra o que bateu. Na diagonal,
// cada erro foi um erro previsto.
export function ErrarOEsperado({ faixas }: { faixas?: Bilhetes["resumo"]["faixas"] }) {
  if (!faixas?.length) return null;
  return (
    <div className={css.blCalibracao}>
      <GraficoDeCalibracao
        titulo="Errar só o esperado: cada seleção, o que o sistema disse contra o que bateu"
        pontos={faixas.map(f => ({
          rotulo: f.faixa,
          previsto: f.previsto,
          aconteceu: f.bateu,
          jogos: f.selecoes,
        }))}
      />
      <p className={css.blExplica}>
        Na diagonal, as chances estão certas: das seleções de 70%, umas 70% batem; das de 10%, uma
        em dez. Acima dela, o sistema foi tímido; abaixo, confiante demais. Faixa com menos de 30
        seleções ainda é sorteio.
      </p>
    </div>
  );
}
