// Pecas dos cards de jogo (bilhete, ao vivo, modal): o escudo e o relogio.
// O desenho e o dos cards de bilhete (bilhetes/Bilhetes.css, bt-*).

import { useState } from "react";
import type { JogoAoVivo } from "../api/tipos";
import { hora } from "../util/numeros";
import "./bilhetes/Bilhetes.css";

// O escudo, ou a inicial do time num circulo quando nao ha escudo (ou ele
// nao carrega): a coluna tem sempre o mesmo tamanho, e os nomes alinham. A
// falha fica no estado do componente - trocar o elemento direto no DOM
// (como era ate 28/09/2026) engana o React no redesenho seguinte.
export function Brasao({ url, nome }: { url?: string | null; nome: string }) {
  const [falhou, setFalhou] = useState(false);
  if (!url || falhou) {
    return (
      <span className="bt-brasao vazio" aria-hidden="true">
        {nome.slice(0, 1)}
      </span>
    );
  }
  return (
    <img className="bt-brasao" src={url} alt="" loading="lazy" onError={() => setFalhou(true)} />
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
  if (jogo?.fase === "fim" || (!jogo && encerrado)) return <span className="bt-hora">Fim</span>;
  if (!jogo || jogo.fase === "antes") return <span className="bt-hora">{hora(inicio)}</span>;
  if (jogo.fase === "intervalo") return <span className="bt-vivo">Intervalo</span>;
  return (
    <span className="bt-vivo">
      <i aria-hidden="true">⚡</i>
      {jogo.minuto}
    </span>
  );
}
