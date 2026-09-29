// O card aberto: as chances, o placar, a leitura, os extras e o elenco.

import { useJogoInteiro } from "../../api/consultas";
import type { Jogo } from "../../api/tipos";
import { Elenco } from "../Elenco";
import { EsqueletoDoCorpo } from "../Esqueletos";
import { Carregando } from "../basicos";
import { Barra } from "./Barras";
import { Extras } from "./Extras";
import { Leitura } from "./Leitura";
import { DistribuicaoGols, MatrizPlacar } from "./Placar";

// O corpo so e montado quando o card abre: com centenas de jogos, montar a
// matriz de cada um travaria a primeira pintura. E o jogo inteiro so vem
// entao (a lista traz o que o card fechado mostra): o esqueleto segura o
// lugar enquanto ele chega.
export function CorpoDoJogo({ id }: { id: number }) {
  const { data: j, error } = useJogoInteiro(id);
  if (error) return <div className="corpo"><Carregando erro={error} /></div>;
  if (!j) return <EsqueletoDoCorpo />;
  return <Corpo j={j} />;
}

function Corpo({ j }: { j: Jogo }) {
  const d = j.deltas ?? {};
  return (
    <div className="corpo">
      <div className="painel">
        <div className="painel-titulo">Chance de cada coisa acontecer
          <i>o número à direita compara com o normal do campeonato</i></div>
        <div className="barras">
          <Barra rotulo="Mais de 0.5 gols" valor={j.over_0_5} cor="var(--ink-2)" delta={d.over_0_5} />
          <Barra rotulo="Mais de 1.5 gols" valor={j.over_1_5} cor="var(--ink-2)" delta={d.over_1_5} />
          <Barra rotulo="Mais de 2.5 gols" valor={j.over_2_5} cor="var(--ink-2)" delta={d.over_2_5} />
          <Barra rotulo="Mais de 3.5 gols" valor={j.over_3_5} cor="var(--ink-2)" delta={d.over_3_5} />
          <Barra rotulo="Mais de 4.5 gols" valor={j.over_4_5} cor="var(--ink-2)" delta={d.over_4_5} />
          <Barra rotulo="Ambas equipes marcam" valor={j.btts} cor="var(--ink-2)" delta={d.btts} />
          <Barra rotulo={`${j.home_short} marca`} valor={j.home_scores} cor="var(--casa)" delta={d.home_scores} />
          <Barra rotulo={`${j.home_short} não leva gol`} valor={j.home_clean_sheet} cor="var(--casa-fraca)" />
          <Barra rotulo={`${j.away_short} marca`} valor={j.away_scores} cor="var(--fora)" delta={d.away_scores} />
          <Barra rotulo={`${j.away_short} não leva gol`} valor={j.away_clean_sheet} cor="var(--fora-fraca)" />
          <Barra rotulo="Mais de 0.5 gols no 1º tempo" valor={j.ht_over_0_5} cor="var(--alerta)" delta={d.ht_over_0_5} />
          <Barra rotulo="Sai gol nos dois tempos" valor={j.gol_nos_dois_tempos} cor="var(--alerta)" />
        </div>
      </div>

      <div className="painel">
        <MatrizPlacar j={j} />
        <div style={{ marginTop: "var(--esp-4)" }}><DistribuicaoGols j={j} /></div>
      </div>

      <div className="painel">
        <div className="painel-titulo">Leitura do jogo</div>
        <Leitura j={j} />
        <ul className="porques">{(j.why ?? []).map((t, i) => <li key={i}>{t}</li>)}</ul>
        <Extras j={j} />
        <Elenco j={j} />
        <div className="amostra">
          <b>{j.lambda_home.toFixed(2)}</b> gols do {j.home_short} e{" "}
          <b>{j.lambda_away.toFixed(2)}</b> do {j.away_short};{" "}
          {j.ht_expected.toFixed(2)} no primeiro tempo e {j.sh_expected.toFixed(2)} no segundo.<br />
          Calculado com {j.home_games} jogos do {j.home_short} em casa e {j.away_games} do{" "}
          {j.away_short} fora. Jogos antigos contam menos, então valem como{" "}
          {j.home_games_eff} e {j.away_games_eff} jogos recentes.
        </div>
      </div>
    </div>
  );
}
