// Pecas dos cards de jogo (bilhete, ao vivo, modal): o escudo e o relogio.
// O desenho e o dos cards de bilhete (bilhetes/Bilhetes.css, bt-*).

import { useState } from "react";
import type { JogoAoVivo } from "../api/tipos";
import { hora } from "../util/numeros";
import css from "./Brasao.module.css";
import { cx } from "./cx";

// O escudo, ou a inicial do time num circulo quando nao ha escudo (ou ele
// nao carrega): a coluna tem sempre o mesmo tamanho, e os nomes alinham. A
// falha fica no estado do componente - trocar o elemento direto no DOM
// (como era ate 28/09/2026) engana o React no redesenho seguinte.
// `paraFoto`: o escudo pelo proprio servidor (/api/escudo) e sem esperar a
// rolagem - a foto do bilhete (componentes/bilhetes/FotoDoBilhete.tsx) e
// desenhada fora da tela, e o site do escudo nao deixa copiar a imagem dele.
// `grande` (07/10/2026): o escudo sozinho em cima do nome, no cabecalho do
// painel do ao vivo - com 18 px ele sumia ao lado do placar.
export function Brasao({
  url,
  nome,
  paraFoto = false,
  grande = false,
}: {
  url?: string | null;
  nome: string;
  paraFoto?: boolean;
  grande?: boolean;
}) {
  const [falhou, setFalhou] = useState(false);
  if (!url || falhou) {
    return (
      <span className={cx(css.btBrasao, grande && css.grande, css.vazio)} aria-hidden="true">
        {nome.slice(0, 1)}
      </span>
    );
  }
  return (
    <img
      className={cx(css.btBrasao, grande && css.grande)}
      src={paraFoto ? `/api/escudo?url=${encodeURIComponent(url)}` : url}
      alt=""
      loading={paraFoto ? "eager" : "lazy"}
      onError={() => setFalhou(true)}
    />
  );
}

// O minuto do jogo rolando, "Intervalo", "Fim" ou a hora marcada.
// `encerrado`: o pipeline ja conferiu o placar final (o jogo pode nem estar
// mais no ao vivo, se foi em outro dia).
export function Relogio({
  jogo,
  inicio,
  encerrado = false,
}: {
  jogo?: JogoAoVivo;
  inicio: string;
  encerrado?: boolean;
}) {
  if (jogo?.fase === "fim" || (!jogo && encerrado)) return <span className={css.btHora}>Fim</span>;
  if (!jogo || jogo.fase === "antes") return <span className={css.btHora}>{hora(inicio)}</span>;
  if (jogo.fase === "intervalo") return <span className={css.btVivo}>Intervalo</span>;
  return (
    <span className={css.btVivo}>
      <svg viewBox="0 0 10 14" aria-hidden="true">
        <path d="M6 0L0 8h4l-1 6l7-9H5.5z" />
      </svg>
      {jogo.minuto}
    </span>
  );
}
