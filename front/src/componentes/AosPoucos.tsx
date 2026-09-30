// Listas compridas desenhadas aos poucos: os primeiros PASSO itens, e mais
// PASSO cada vez que a pessoa rola perto do fim (sem botao, como um feed).
// Desenhar os 967 jogos de uma vez criava ~51 mil elementos e travava a
// tela ~0,7 s no PC (28/09/2026) - no celular, segundos.
//
// `recomeco`: o que, mudando, volta a lista ao comeco (o filtro, o dia, a
// busca). Nao e a lista em si: ela e refeita a cada leitura do ao vivo, e
// voltar ao comeco a cada 30 s puxaria o chao de quem esta rolando.

import { startTransition, useEffect, useRef, useState } from "react";
import css from "./AosPoucos.module.css";

const PASSO = 30;
// Comeca a desenhar o proximo lote quando o fim esta a esta distancia: com
// folga, a pessoa nao chega a ver o fim.
const ANTES_DO_FIM = "1200px";

export function useAosPoucos<T>(lista: T[], recomeco: string, passo = PASSO) {
  const [quantos, setQuantos] = useState(passo);
  const fim = useRef<HTMLDivElement>(null);

  // Filtro novo: volta ao primeiro lote (no proprio desenho, sem efeito).
  const [recomecoAtual, setRecomecoAtual] = useState(recomeco);
  if (recomecoAtual !== recomeco) {
    setRecomecoAtual(recomeco);
    setQuantos(passo);
  }

  const faltam = quantos < lista.length;
  // Um observador novo a cada lote: ele avisa logo de cara se o fim ainda
  // esta perto (tela alta, lote curto), e o lote seguinte entra sozinho.
  // biome-ignore lint/correctness/useExhaustiveDependencies: `quantos` e o gatilho (um lote novo pede um observador novo).
  useEffect(() => {
    const elemento = fim.current;
    if (!elemento || !faltam) return;
    const observador = new IntersectionObserver(
      ([visto]) => {
        if (visto?.isIntersecting) {
          // Transicao: um toque ou uma tecla no meio do desenho passa na frente.
          startTransition(() => setQuantos(q => q + passo));
        }
      },
      { rootMargin: `0px 0px ${ANTES_DO_FIM} 0px` },
    );
    observador.observe(elemento);
    return () => observador.disconnect();
  }, [quantos, faltam, passo]);

  const fimDaLista = faltam ? <div ref={fim} className={css.aosPoucos} aria-hidden="true" /> : null;
  return { visiveis: faltam ? lista.slice(0, quantos) : lista, fimDaLista };
}
