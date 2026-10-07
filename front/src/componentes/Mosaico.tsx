// Cards de alturas diferentes sem buraco: em vez de linhas (cada uma na
// altura do seu maior card, deixando vazio embaixo dos menores), colunas
// independentes - cada card entra na coluna mais curta ate ali. A leitura
// continua da esquerda para a direita, de cima para baixo, na ordem da lista.
//
// Ate 6 colunas (monitor ultrawide), cada uma com pelo menos LARGURA_MINIMA; com menos cards que
// colunas, os que ha esticam e ocupam a largura toda. Na primeira vez a
// altura de cada card e uma estimativa (`peso`); desenhado, cada um e medido
// e a divisao e refeita com a altura de verdade (as colunas tem a mesma
// largura, entao trocar de coluna nao muda a altura de ninguem).
//
// As alturas chegam por ResizeObserver: o navegador avisa quando um card
// muda de tamanho, depois de ele mesmo calcular o layout. Ate 28/09/2026 cada
// redesenho (o ao vivo redesenha a cada 30 s) lia a altura de todos os cards
// na hora, o que obriga o navegador a refazer o layout inteiro ali mesmo.

import {
  type CSSProperties,
  type ReactNode,
  type RefObject,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useAosPoucos } from "./AosPoucos";
import { Barreira } from "./Barreira";
import css from "./Mosaico.module.css";

const LARGURA_MINIMA = 420;
const MAXIMO_DE_COLUNAS = 6;
const VAO = 16;
// Diferenca de altura que nao muda nada na divisao (evita redesenhar por 1px).
const TOLERANCIA = 2;

// Quantas colunas cabem na largura da caixa.
function useColunas(caixa: RefObject<HTMLDivElement | null>, larguraMinima: number) {
  const [cabem, setCabem] = useState(MAXIMO_DE_COLUNAS);
  useLayoutEffect(() => {
    const elemento = caixa.current;
    if (!elemento) return;
    const medir = () => {
      const largura = elemento.clientWidth;
      if (!largura) return;
      setCabem(
        Math.max(
          1,
          Math.min(MAXIMO_DE_COLUNAS, Math.floor((largura + VAO) / (larguraMinima + VAO))),
        ),
      );
    };
    medir();
    const observador = new ResizeObserver(medir);
    observador.observe(elemento);
    return () => observador.disconnect();
  }, [caixa, larguraMinima]);
  return cabem;
}

// A altura de cada card desenhado, pela chave. `arrumacao` muda quando um
// card entra, sai ou troca de coluna (ai o elemento e outro, e e observado
// de novo).
function useAlturas(caixa: RefObject<HTMLDivElement | null>, arrumacao: string) {
  const [alturas, setAlturas] = useState<Map<string, number>>(new Map());
  // biome-ignore lint/correctness/useExhaustiveDependencies: a arrumacao e o gatilho (cards novos pedem observar de novo).
  useLayoutEffect(() => {
    const elemento = caixa.current;
    if (!elemento) return;
    const observador = new ResizeObserver(entradas => {
      setAlturas(antes => {
        let depois: Map<string, number> | null = null;
        for (const entrada of entradas) {
          const card = entrada.target as HTMLElement;
          const chave = card.dataset.mosaico!;
          const altura = entrada.borderBoxSize?.[0]?.blockSize ?? card.offsetHeight;
          if (Math.abs((antes.get(chave) ?? -99) - altura) > TOLERANCIA) {
            depois ??= new Map(antes);
            depois.set(chave, altura);
          }
        }
        return depois ?? antes;
      });
    });
    for (const card of elemento.querySelectorAll<HTMLElement>("[data-mosaico]")) {
      observador.observe(card);
    }
    return () => observador.disconnect();
  }, [caixa, arrumacao]);
  return alturas;
}

// Com `recomeco` (o filtro da lista), os cards entram aos poucos
// (AosPoucos): um card novo so entra embaixo, entao os ja desenhados nao
// mudam de coluna.
export function Mosaico<T>({
  itens: todos,
  chave,
  peso,
  render,
  recomeco,
  larguraMinima = LARGURA_MINIMA,
}: {
  itens: T[];
  chave: (item: T) => string | number;
  peso: (item: T) => number;
  render: (item: T) => ReactNode;
  recomeco?: string;
  // Listas de cards largos (tabelas) pedem colunas mais largas.
  larguraMinima?: number;
}) {
  const { visiveis: itens, fimDaLista } = useAosPoucos(
    todos,
    recomeco ?? "",
    recomeco === undefined ? Number.MAX_SAFE_INTEGER : undefined,
  );
  const caixa = useRef<HTMLDivElement>(null);
  const cabem = useColunas(caixa, larguraMinima);
  const [arrumacao, setArrumacao] = useState("");
  const alturas = useAlturas(caixa, arrumacao);

  const colunas = useMemo(() => {
    const quantas = Math.max(1, Math.min(cabem, itens.length));
    const saida: T[][] = Array.from({ length: quantas }, () => []);
    const somas = new Array<number>(quantas).fill(0);
    for (const item of itens) {
      const maisCurta = somas.indexOf(Math.min(...somas));
      saida[maisCurta]!.push(item);
      somas[maisCurta]! += (alturas.get(String(chave(item))) ?? peso(item)) + VAO;
    }
    return saida;
  }, [itens, cabem, alturas, chave, peso]);

  // A arrumacao desenhada: quando ela muda, os cards sao observados de novo.
  const desenhada = colunas.map(c => c.map(chave).join(",")).join("|");
  useLayoutEffect(() => {
    setArrumacao(desenhada);
  }, [desenhada]);

  return (
    <>
      <div
        ref={caixa}
        className={css.mosaico}
        style={{ "--colunas": colunas.length } as CSSProperties}
      >
        {colunas.map((coluna, i) => (
          <div key={i} className={css.mosaicoColuna}>
            {coluna.map(item => (
              <div key={chave(item)} data-mosaico={String(chave(item))}>
                <Barreira tamanho="card" onde="card do mosaico">
                  {render(item)}
                </Barreira>
              </div>
            ))}
          </div>
        ))}
      </div>
      {fimDaLista}
    </>
  );
}
