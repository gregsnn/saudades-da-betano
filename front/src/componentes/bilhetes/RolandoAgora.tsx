// A faixa dos jogos que estao rolando e tem bilhete no dia, como o letreiro
// da TV: rola sozinha, para com o mouse em cima, e o jogo em que acabou de
// sair gol ganha a etiqueta GOL. So aparece quando ha algum jogo rolando.
//
// O gol e notado de duas maneiras: pelo relogio (o ultimo gol do jogo saiu
// ha no maximo 2 minutos de jogo, vindo dos eventos do servidor) e pelo placar
// que subiu entre uma leitura do ao vivo e a seguinte (a etiqueta fica 90 s).
// A primeira vale ao abrir a tela; a segunda cobre o que o servidor nao viu.

import { type CSSProperties, useEffect, useMemo, useRef, useState } from "react";
import type { Bilhete, JogoAoVivo } from "../../api/tipos";
import { RODANDO } from "../../util/aovivo";
import css from "./bilhetes.module.css";
import type { JogosAoVivo } from "./CartaoDoBilhete";

const MINUTOS_DO_GOL_RECENTE = 2;
const ETIQUETA_MS = 90_000;
// Segundos de rolagem por jogo: o letreiro anda numa velocidade de leitura.
const SEGUNDOS_POR_JOGO = 7;

// "33'" -> 33; "45+2'" -> 45; sem numero -> null.
const minutoDe = (texto: string) => {
  const n = Number.parseInt(texto, 10);
  return Number.isNaN(n) ? null : n;
};

function golPeloRelogio(j: JogoAoVivo) {
  const agora = minutoDe(j.minuto);
  const minutos = j.eventos.filter(e => e.tipo.startsWith("gol")).map(e => minutoDe(e.minuto));
  const ultimo = Math.max(-1, ...minutos.filter(m => m !== null));
  return (
    agora !== null && ultimo >= 0 && agora >= ultimo && agora - ultimo <= MINUTOS_DO_GOL_RECENTE
  );
}

// Os jogos cujo placar subiu desde a leitura anterior, e quando.
function useGolsNovos(jogos: JogoAoVivo[]) {
  const vistos = useRef(new Map<number, number>());
  const [novos, setNovos] = useState(new Map<number, number>());
  useEffect(() => {
    const achados: number[] = [];
    for (const j of jogos) {
      const total = j.placar[0] + j.placar[1];
      const antes = vistos.current.get(j.id);
      if (antes !== undefined && total > antes) achados.push(j.id);
      vistos.current.set(j.id, total);
    }
    if (!achados.length) return;
    const quando = Date.now();
    setNovos(m => new Map([...m, ...achados.map(id => [id, quando] as const)]));
  }, [jogos]);
  // Tira a etiqueta quando o prazo dela acaba.
  useEffect(() => {
    if (!novos.size) return;
    const falta = Math.min(...[...novos.values()].map(ts => ts + ETIQUETA_MS - Date.now()));
    const t = setTimeout(
      () => setNovos(m => new Map([...m].filter(([, ts]) => Date.now() - ts < ETIQUETA_MS))),
      Math.max(falta, 0) + 50,
    );
    return () => clearTimeout(t);
  }, [novos]);
  return novos;
}

function Lista({
  jogos,
  gol,
  copia = false,
}: {
  jogos: JogoAoVivo[];
  gol: (j: JogoAoVivo) => boolean;
  copia?: boolean;
}) {
  return (
    <ul aria-hidden={copia || undefined}>
      {jogos.map(j => (
        <li key={j.id}>
          {j.casa}
          <b>
            {j.placar[0]}–{j.placar[1]}
          </b>
          {j.fora}
          <i>{j.minuto}</i>
          {gol(j) && <em>GOL</em>}
        </li>
      ))}
    </ul>
  );
}

export function RolandoAgora({ bilhetes, jogos }: { bilhetes: Bilhete[]; jogos: JogosAoVivo }) {
  const rolando = useMemo(() => {
    const ids = new Set(bilhetes.flatMap(b => b.selecoes.map(s => s.fixture_id)));
    return [...ids].flatMap(id => {
      const j = jogos.get(id);
      return j && RODANDO.has(j.fase) ? [j] : [];
    });
  }, [bilhetes, jogos]);
  const novos = useGolsNovos(rolando);
  if (!rolando.length) return null;
  const gol = (j: JogoAoVivo) => novos.has(j.id) || golPeloRelogio(j);
  // Quem teve gol vai na frente; o resto fica na ordem de sempre.
  const ordenados = [...rolando].sort((a, b) => Number(gol(b)) - Number(gol(a)));
  const duracao = { "--duracao": `${Math.max(20, ordenados.length * SEGUNDOS_POR_JOGO)}s` };
  return (
    <section className={css.blRolando} aria-label="Jogos rolando agora">
      <b>Rolando agora</b>
      <div className={css.blRolandoJanela}>
        <div className={css.blRolandoPista} style={duracao as CSSProperties}>
          <Lista jogos={ordenados} gol={gol} />
          <Lista jogos={ordenados} gol={gol} copia />
        </div>
      </div>
    </section>
  );
}
