// A foto de um bilhete para compartilhar (05/10/2026), do jeito do CodeSnap:
// o card na versao limpa (sem aposta nem retorno: so as selecoes, as chances
// e a situacao), numa moldura com a assinatura do painel. Desenhada fora da
// tela, vira PNG no navegador (html-to-image, baixado so no primeiro clique)
// e vai para o compartilhar do celular ou a area de transferencia.

import { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import type { Bilhete } from "../../api/tipos";
import type { EstadosAoVivo } from "../../util/bilhetes";
import { type ComoFoi, compartilharImagem } from "../../util/compartilhar";
import { CartaoDoBilhete, type JogosAoVivo, type JogosPrevistos } from "./CartaoDoBilhete";
import css from "./FotoDoBilhete.module.css";

function quando(agora: Date) {
  const dia = agora.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" });
  const hora = agora.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  return `${dia} · ${hora}`;
}

// Espera os escudos carregarem: sem isso a foto sai com o circulo vazio.
async function imagensProntas(no: HTMLElement) {
  await Promise.all(
    [...no.querySelectorAll("img")].map(img =>
      img.complete ? Promise.resolve() : img.decode().catch(() => undefined),
    ),
  );
}

export function FotoDoBilhete({
  b,
  jogos,
  estados,
  previstos,
  aoTerminar,
}: {
  b: Bilhete;
  jogos: JogosAoVivo;
  estados: EstadosAoVivo;
  previstos: JogosPrevistos;
  aoTerminar: (como: ComoFoi | "falhou") => void;
}) {
  const moldura = useRef<HTMLDivElement>(null);
  // biome-ignore lint/correctness/useExhaustiveDependencies: tira a foto uma vez, ao montar.
  useEffect(() => {
    let vivo = true;
    (async () => {
      const no = moldura.current;
      if (!no) return;
      try {
        await imagensProntas(no);
        const { toBlob } = await import("html-to-image");
        // includeQueryParams: todo escudo vem de /api/escudo?url=..., e sem
        // isto a biblioteca guarda as imagens pelo endereco sem o "?" e poe
        // o primeiro escudo nos dois times (05/10/2026, Recoleta x Libertad).
        const blob = await toBlob(no, { pixelRatio: 2, includeQueryParams: true });
        if (!blob) throw new Error("a foto saiu vazia");
        const nome = `bilhete-${b.dia}-${b.id}.png`;
        const como = await compartilharImagem(blob, nome);
        if (vivo) aoTerminar(como);
      } catch {
        if (vivo) aoTerminar("falhou");
      }
    })();
    return () => {
      vivo = false;
    };
  }, []);

  return createPortal(
    <div className={css.foraDaTela} aria-hidden="true">
      <div ref={moldura} className={css.moldura}>
        <CartaoDoBilhete b={b} jogos={jogos} estados={estados} previstos={previstos} limpo />
        <div className={css.assinatura}>
          <b>
            Futebol Gols<span>.</span>
          </b>
          <span>{quando(new Date())}</span>
        </div>
      </div>
    </div>,
    document.body,
  );
}
