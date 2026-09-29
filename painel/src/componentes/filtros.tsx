// Os filtros da aba Jogos: dia, campeonato e busca.

import type { Jogo } from "../api/tipos";
import css from "../ui/controles.module.css";
import { cx } from "../ui/cx";
import { nomeCurto, slug } from "../util/ligas";
import { diasAte, normalizar } from "../util/numeros";

export function passaNoDia(j: Pick<Jogo, "utc_date">, filtro: string, hoje = new Date()) {
  const d = diasAte(j.utc_date, hoje);
  if (filtro === "todos") return true;
  if (filtro === "3") return d <= 2;
  if (filtro === "7") return d <= 6;
  return d === Number(filtro);
}

// Os dias que realmente tem jogo viram filtro. Em parada de selecao as
// ligas ficam semanas sem jogar: os recortes curtos so aparecem quando ha
// jogo neles, e o padrao cai para o primeiro que tiver.
export function opcoesDeDia(lista: Pick<Jogo, "utc_date">[], hoje = new Date()) {
  const dias = lista.map(j => diasAte(j.utc_date, hoje));
  const tem = (filtro: string) => lista.some(j => passaNoDia(j, filtro, hoje));
  const nomes: Record<number, string> = { 0: "Hoje", 1: "Amanhã", 2: "Depois de amanhã" };
  const opcoes: [string, string][] = [];
  if (tem("3")) opcoes.push(["3", "Próximos 3 dias"]);
  [0, 1, 2].forEach(d => {
    if (dias.includes(d)) opcoes.push([String(d), nomes[d]!]);
  });
  if (tem("7") && dias.some(d => d > 2)) opcoes.push(["7", "Próximos 7 dias"]);
  if (dias.some(d => d > 6)) opcoes.push(["todos", "Tudo o que já tem data"]);
  return opcoes.length ? opcoes : [["todos", "Tudo o que já tem data"] as [string, string]];
}

// Por nome, com quantos jogos cada competicao tem. O valor e o slug do
// campeonato - o mesmo do endereco (#jogos/<slug>) e do menu lateral.
export function opcoesDeLiga(lista: Pick<Jogo, "league" | "league_curto">[]): [string, string][] {
  const contagem = new Map<string, { nome: string; n: number }>();
  for (const j of lista) {
    const chave = slug(j.league);
    const atual = contagem.get(chave) ?? { nome: nomeCurto(j.league, j.league_curto), n: 0 };
    atual.n += 1;
    contagem.set(chave, atual);
  }
  const ordenadas = [...contagem].sort((a, b) => a[1].nome.localeCompare(b[1].nome));
  return [
    ["todas", `Todos os campeonatos (${lista.length})`],
    ...ordenadas.map(([codigo, { nome, n }]): [string, string] => [codigo, `${nome} (${n})`]),
  ];
}

// O jogo e do campeonato do endereco? Sem campeonato, todos sao.
export function doCampeonato(j: Pick<Jogo, "league">, campeonato: string | null) {
  return !campeonato || slug(j.league) === campeonato;
}

export function casaComBusca(
  jogo: Pick<Jogo, "home" | "away" | "home_short" | "away_short">,
  termo: string,
) {
  if (!termo) return true;
  const alvo = normalizar(`${jogo.home_short} ${jogo.away_short} ${jogo.home} ${jogo.away}`);
  return normalizar(termo)
    .split(/\s+/)
    .every(parte => alvo.includes(parte));
}

export function ChipsDia({
  opcoes,
  atual,
  aoTrocar,
}: {
  opcoes: [string, string][];
  atual: string;
  aoTrocar: (v: string) => void;
}) {
  return (
    <div className={css.chips}>
      {opcoes.map(([v, r]) => (
        <button
          type="button"
          key={v}
          className={cx(css.chip, v === atual ? css.on : undefined)}
          onClick={() => aoTrocar(v)}
        >
          {r}
        </button>
      ))}
    </div>
  );
}
