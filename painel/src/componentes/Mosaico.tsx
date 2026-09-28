// Cards de alturas diferentes sem buraco: em vez de linhas (cada uma na
// altura do seu maior card, deixando vazio embaixo dos menores), colunas
// independentes - cada card entra na coluna mais curta ate ali. A leitura
// continua da esquerda para a direita, de cima para baixo, na ordem da lista.
//
// Ate 3 colunas, cada uma com pelo menos LARGURA_MINIMA; com menos cards que
// colunas, os que ha esticam e ocupam a largura toda. Na primeira vez a
// altura de cada card e uma estimativa (`peso`); desenhado, cada um e medido
// e a divisao e refeita com a altura de verdade (as colunas tem a mesma
// largura, entao trocar de coluna nao muda a altura de ninguem).

import { type ReactNode, useLayoutEffect, useRef, useState } from "react";
import { useAosPoucos } from "./AosPoucos";
import { Barreira } from "./Barreira";

const LARGURA_MINIMA = 300;
const MAXIMO_DE_COLUNAS = 3;
const VAO = 16;

// Com `recomeco` (o filtro da lista), os cards entram aos poucos
// (AosPoucos): um card novo so entra embaixo, entao os ja desenhados nao
// mudam de coluna.
export function Mosaico<T>({ itens: todos, chave, peso, render, recomeco }: {
  itens: T[];
  chave: (item: T) => string | number;
  peso: (item: T) => number;
  render: (item: T) => ReactNode;
  recomeco?: string;
}) {
  const { visiveis: itens, fimDaLista } = useAosPoucos(
    todos, recomeco ?? "", recomeco === undefined ? Number.MAX_SAFE_INTEGER : undefined);
  const caixa = useRef<HTMLDivElement>(null);
  const [cabem, setCabem] = useState(MAXIMO_DE_COLUNAS);
  const [medidas, setMedidas] = useState<Map<string, number>>(new Map());

  useLayoutEffect(() => {
    const elemento = caixa.current;
    if (!elemento) return;
    const medir = () => {
      const largura = elemento.clientWidth;
      if (!largura) return;
      setCabem(Math.max(1, Math.min(MAXIMO_DE_COLUNAS,
        Math.floor((largura + VAO) / (LARGURA_MINIMA + VAO)))));
    };
    medir();
    const observador = new ResizeObserver(medir);
    observador.observe(elemento);
    return () => observador.disconnect();
  }, []);

  // Depois de cada desenho: a altura de verdade de cada card. So muda o
  // estado se alguma mudou (mais de 2px) - senao o desenho seguinte mediria
  // de novo, para sempre.
  useLayoutEffect(() => {
    const elemento = caixa.current;
    if (!elemento) return;
    const novas = new Map<string, number>();
    elemento.querySelectorAll<HTMLElement>("[data-mosaico]").forEach(card => {
      novas.set(card.dataset.mosaico!, card.offsetHeight);
    });
    const mudou = novas.size !== medidas.size
      || [...novas].some(([k, v]) => Math.abs((medidas.get(k) ?? -99) - v) > 2);
    if (mudou) setMedidas(novas);
  });

  const quantas = Math.max(1, Math.min(cabem, itens.length));
  const colunas: T[][] = Array.from({ length: quantas }, () => []);
  const alturas = new Array<number>(quantas).fill(0);
  for (const item of itens) {
    const maisCurta = alturas.indexOf(Math.min(...alturas));
    colunas[maisCurta]!.push(item);
    alturas[maisCurta]! += (medidas.get(String(chave(item))) ?? peso(item)) + VAO;
  }

  return (
    <>
    <div ref={caixa} className="mosaico"
      style={{ gridTemplateColumns: `repeat(${quantas}, minmax(0, 1fr))` }}>
      {colunas.map((coluna, i) => (
        <div key={i} className="mosaico-coluna">
          {coluna.map(item => (
            <div key={chave(item)} data-mosaico={String(chave(item))}>
              <Barreira tamanho="card" onde="card do mosaico">{render(item)}</Barreira>
            </div>
          ))}
        </div>
      ))}
    </div>
    {fimDaLista}
    </>
  );
}
