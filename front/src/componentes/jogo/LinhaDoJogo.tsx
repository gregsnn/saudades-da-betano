// Um jogo na lista: uma linha compacta - hora, os dois times, os gols
// esperados e as chances de cada resultado. Clicar escolhe o jogo (o painel
// ao lado mostra o resto).

import type { JogoDaLista } from "../../api/tipos";
import { cx } from "../../ui/cx";
import linha from "../../ui/linha.module.css";
import { hora, num, pct } from "../../util/numeros";
import { Escudo } from "../basicos";
import { ResumoDestaque, temDestaque } from "./Leitura";
import css from "./Lista.module.css";

const DIAS = ["dom", "seg", "ter", "qua", "qui", "sex", "sáb"];

// A regua e a do campeonato (back/modelo/modelo_de_gols/leitura.py): 3,6 gols
// e muito numa liga e normal em outra.
const ETIQUETA_DA_LEITURA: Record<string, string> = {
  gols: "Mais gols que o normal",
  poucos: "Menos gols que o normal",
};

export function LinhaDoJogo({
  j,
  ativa,
  comLiga,
  aoEscolher,
}: {
  j: JogoDaLista;
  ativa: boolean;
  // Nas ordens sem cabecalho de campeonato, a linha diz de qual e.
  comLiga: boolean;
  aoEscolher: () => void;
}) {
  const data = new Date(j.utc_date);
  const dia = String(data.getDate()).padStart(2, "0");
  const mes = String(data.getMonth() + 1).padStart(2, "0");
  const etiqueta = ETIQUETA_DA_LEITURA[j.tag];
  return (
    <button
      type="button"
      className={cx(linha.base, css.linha, ativa ? linha.ativa : undefined)}
      aria-pressed={ativa}
      onClick={aoEscolher}
    >
      <span className={css.hora}>
        <b>{hora(j.utc_date)}</b>
        <i>
          {DIAS[data.getDay()]} {dia}/{mes}
        </i>
      </span>
      <span className={css.times}>
        {comLiga && <span className={css.liga}>{j.league_nome}</span>}
        <span className={css.time}>
          <Escudo pequeno url={j.home_crest} />
          <span className={css.nome}>{j.home_short}</span>
        </span>
        <span className={css.time}>
          <Escudo pequeno url={j.away_crest} />
          <span className={css.nome}>{j.away_short}</span>
        </span>
        {(etiqueta || j.confidence === "baixa") && (
          <span className={css.etiquetas}>
            {etiqueta && <span className={cx(css.etiqueta, css[j.tag])}>{etiqueta}</span>}
            {j.confidence === "baixa" && (
              <span className={cx(css.etiqueta, css.baixa)}>Confiança baixa</span>
            )}
          </span>
        )}
      </span>
      <span className={cx(css.destaque, temDestaque(j) ? undefined : css.semDestaque)}>
        <ResumoDestaque j={j} />
      </span>
      <span className={css.gols}>
        <b>{num(j.expected_total, 2)}</b>
        <i>gols</i>
      </span>
      <span className={css.chances}>
        <span className={css.pcts}>
          <b className={css.pCasa}>{pct(j.home_win)}</b>
          <b>{pct(j.draw)}</b>
          <b className={css.pFora}>{pct(j.away_win)}</b>
        </span>
        <span className={css.faixa} aria-hidden="true">
          <i className={css.fCasa} style={{ flexGrow: j.home_win }} />
          <i className={css.fEmpate} style={{ flexGrow: j.draw }} />
          <i className={css.fFora} style={{ flexGrow: j.away_win }} />
        </span>
      </span>
    </button>
  );
}
