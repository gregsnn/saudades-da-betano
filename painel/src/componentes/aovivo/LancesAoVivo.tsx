// O que o FotMob conta do jogo ao vivo (servidor/ao_vivo.py): as
// estatisticas do momento e a linha do tempo de gols e cartoes - inteira,
// mesmo a parte em que ninguem estava com o painel aberto.

import type { CSSProperties } from "react";
import type { EstatisticasAoVivo, EventoAoVivo, Lance } from "../../api/tipos";
import { cx } from "../../ui/cx";
import { pct } from "../../util/numeros";
import css from "./LancesAoVivo.module.css";

// (campo, rotulo, formato). A ordem e a de um app de placar: primeiro o que
// mais diz do jogo.
const LINHAS: [keyof EstatisticasAoVivo, string, (v: number) => string][] = [
  ["posse", "Posse", v => `${v}%`],
  ["xg", "Gols esperados (xG)", v => v.toFixed(2).replace(".", ",")],
  ["chutes", "Chutes", v => String(v)],
  ["chutes_no_gol", "No gol", v => String(v)],
  ["grandes_chances", "Grandes chances", v => String(v)],
  ["escanteios", "Escanteios", v => String(v)],
  ["faltas", "Faltas", v => String(v)],
  ["impedimentos", "Impedimentos", v => String(v)],
  ["defesas", "Defesas do goleiro", v => String(v)],
  ["amarelos", "Cartões amarelos", v => String(v)],
  ["vermelhos", "Cartões vermelhos", v => String(v)],
];

// Cada numero em duas barras, mandante (azul) contra visitante (laranja),
// na proporcao dos dois: a comparacao sai de um olhar.
export function Estatisticas({ e }: { e?: EstatisticasAoVivo | null }) {
  if (!e) return null;
  // Linha zerada dos dois lados (nenhum vermelho) so ocupa espaco.
  const linhas = LINHAS.filter(([campo]) => e[campo] && e[campo]![0] + e[campo]![1] > 0);
  if (!linhas.length) return null;
  return (
    <div className={css.avEstatisticas}>
      {linhas.map(([campo, rotulo, formato]) => {
        const [casa, fora] = e[campo]!;
        const soma = casa + fora;
        const parteCasa = soma ? casa / soma : 0.5;
        return (
          <div key={campo} className="">
            <div className={css.avEstatNumeros}>
              <b>{formato(casa)}</b>
              <span>{rotulo}</span>
              <b>{formato(fora)}</b>
            </div>
            <div className={css.avEstatBarra} aria-hidden="true">
              <i className={css.casa} style={{ "--parte": parteCasa } as CSSProperties} />
              <i className={css.fora} style={{ "--parte": 1 - parteCasa } as CSSProperties} />
            </div>
          </div>
        );
      })}
    </div>
  );
}

const NOME_DO_LANCE: Record<Lance["tipo"], string> = {
  gol: "Gol",
  gol_contra: "Gol contra",
  amarelo: "Amarelo",
  vermelho: "Vermelho",
};

// O FotMob manda "<TBD>" quando nao sabe quem fez (selecoes pequenas); o
// servidor ja limpa, isto cobre o que estiver guardado de antes.
const semNome = (nome: string) => !nome || /^\W*(tbd|unknown)?\W*$/i.test(nome.trim());

// A chance calculada no momento do gol, quando o servidor viu o gol
// acontecer (o evento dele tem o mesmo placar).
function chanceNoGol(lance: Lance, eventos: EventoAoVivo[]) {
  if (!lance.tipo.startsWith("gol")) return null;
  const e = eventos.find(
    x =>
      x.tipo.startsWith("gol") &&
      x.placar[0] === lance.placar[0] &&
      x.placar[1] === lance.placar[1],
  );
  return e ? `+2.5 ${pct(e.chances.over_2_5 ?? 0)} · ambas ${pct(e.chances.btts ?? 0)}` : null;
}

export function LinhaDoTempo({
  lances,
  eventos = [],
}: {
  lances?: Lance[] | null;
  eventos?: EventoAoVivo[];
}) {
  if (!lances?.length) return null;
  return (
    <ol className={css.avLances}>
      {[...lances].reverse().map((l, i) => {
        const chance = chanceNoGol(l, eventos);
        return (
          <li key={i} className={cx(css.avLance, css[l.lado], css[l.tipo])}>
            <span className={css.avLanceMinuto}>{l.minuto}</span>
            <span className={css.avLanceMarca} role="img" aria-label={NOME_DO_LANCE[l.tipo]} />
            <span className={css.avLanceTexto}>
              <b>{semNome(l.jogador) ? NOME_DO_LANCE[l.tipo] : l.jogador}</b>
              {l.tipo.startsWith("gol") && (
                <>
                  {" "}
                  · {l.placar[0]}x{l.placar[1]}
                </>
              )}
              {l.tipo === "gol_contra" && " (contra)"}
              {chance && <span className={css.avLanceChance}>{chance}</span>}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
