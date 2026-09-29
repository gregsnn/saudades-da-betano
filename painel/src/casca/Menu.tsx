// O menu lateral em arvore: cada aba e, dentro dela, os campeonatos que ela
// tem agora, agrupados por regiao. No computador fica fixo a esquerda; no
// celular vira uma gaveta, aberta pelo botao do cabecalho (App.tsx).
//
// Os campeonatos de cada aba vem prontos no meta.json (poucos KB), e os do
// Ao vivo, do retrato ao vivo: o menu esta em toda tela, e ate 28/09/2026
// ele baixava o jogos.json inteiro (6 MB) so para contar campeonatos. Uma
// aba so mostra os campeonatos que tem hoje - o Ao vivo, so os que jogam
// hoje.
//
// O desenho segue o que se repete nas referencias de arvore lateral (a barra
// do shadcn/ui, o guia da Alf Design, o artigo da Toptal sobre menus
// multinivel): o pai em negrito, com icone e seta a direita; os filhos
// menores e mais claros, recuados sob uma linha-guia vertical que sai do
// icone do pai; uma secao aberta por vez.

import { useEffect, useMemo, useState } from "react";
import { useMeta } from "../api/consultas";
import type { AoVivo } from "../api/tipos";
import { ABAS, endereco, type IdDaAba, type Rota } from "../navegacao";
import { cx } from "../ui/cx";
import { agrupar, type ItemDoMenu, nomeCurto, slug } from "../util/ligas";
import css from "./Menu.module.css";

const RODANDO = new Set(["1t", "intervalo", "2t"]);

function contar(ligas: string[], curtos: Map<string, string>, rolando?: Set<string>): ItemDoMenu[] {
  const n = new Map<string, number>();
  for (const liga of ligas) n.set(liga, (n.get(liga) ?? 0) + 1);
  return [...n].map(([liga, total]) => ({
    liga,
    curto: nomeCurto(liga, curtos.get(liga)),
    n: total,
    aoVivo: rolando?.has(liga),
  }));
}

// Os campeonatos de cada aba, e o nome curto de cada slug (para o
// cabecalho dizer "Jogos › Brasileirão Série A").
export function useCampeonatos(aoVivo?: AoVivo) {
  const { data: meta } = useMeta();

  return useMemo(() => {
    const prontos = meta?.campeonatos;
    const curtos = new Map<string, string>();
    for (const c of prontos?.jogos ?? []) if (c.curto) curtos.set(c.liga, c.curto);
    const rolando = new Set(
      (aoVivo?.jogos ?? []).filter(j => RODANDO.has(j.fase)).map(j => j.liga),
    );
    const itens = (lista?: { liga: string; n: number }[]): ItemDoMenu[] =>
      (lista ?? []).map(c => ({
        liga: c.liga,
        curto: nomeCurto(c.liga, curtos.get(c.liga)),
        n: c.n,
      }));

    const porAba: Partial<Record<IdDaAba, ItemDoMenu[]>> = {
      jogos: itens(prontos?.jogos),
      "ao-vivo": contar(
        (aoVivo?.jogos ?? []).map(j => j.liga),
        curtos,
        rolando,
      ),
      resultados: itens(prontos?.resultados),
      revisao: itens(prontos?.revisao),
    };
    const nomes = new Map<string, string>();
    for (const itens of Object.values(porAba))
      for (const i of itens ?? []) nomes.set(slug(i.liga), i.curto);
    return { porAba, nomes };
  }, [meta, aoVivo]);
}

// Um icone por aba, a traco, na cor do texto: ajuda o olho a achar a aba
// sem ler, e marca a coluna de onde sai a linha-guia dos campeonatos.
const ICONES: Record<IdDaAba, string> = {
  jogos: "M8 1.5a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13ZM8 4.6l2.3 1.7-.9 2.7H6.6l-.9-2.7L8 4.6Z",
  "ao-vivo": "M8 6a2 2 0 1 0 0 4 2 2 0 0 0 0-4ZM4.3 3.8a6 6 0 0 0 0 8.4M11.7 3.8a6 6 0 0 1 0 8.4",
  resultados: "M3 8.5l3 3 7-7",
  revisao: "M7 2.5a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9Zm3.3 7.8L14 14",
  desempenho: "M2.5 13.5h11M4.5 11V8M8 11V4.5M11.5 11V6.5",
  // Um bilhete com o picote no meio.
  bilhetes: "M2.5 4.5h11v2a1.5 1.5 0 0 0 0 3v2h-11v-2a1.5 1.5 0 0 0 0-3v-2ZM9.5 4.5v7",
};

function Icone({ aba }: { aba: IdDaAba }) {
  return (
    <svg className={css.menuIcone} viewBox="0 0 16 16" aria-hidden="true">
      <path d={ICONES[aba]} />
    </svg>
  );
}

export function Menu({
  rota,
  aoVivo,
  aoEscolher,
}: {
  rota: Rota;
  aoVivo?: AoVivo;
  aoEscolher: () => void;
}) {
  const { porAba } = useCampeonatos(aoVivo);
  // Sanfona: uma aba aberta por vez - a em que a pessoa esta. Abrir outra
  // pela seta fecha a anterior; assim a lista de 27 campeonatos nao empurra
  // as outras abas para fora da tela.
  const [aberta, setAberta] = useState<IdDaAba | null>(rota.aba);
  useEffect(() => {
    setAberta(rota.aba);
  }, [rota.aba]);

  return (
    <nav className={css.menu} aria-label="Seções do painel">
      <ul className={css.menuAbas}>
        {ABAS.map(aba => {
          const itens = aba.porCampeonato ? (porAba[aba.id] ?? []) : [];
          const temSub = itens.length > 0;
          const estaAberta = aberta === aba.id && temSub;
          const naAba = rota.aba === aba.id;
          const noTopo = naAba && !rota.campeonato;
          const rolando = aba.id === "ao-vivo" && itens.some(i => i.aoVivo);
          return (
            <li key={aba.id} className={cx(css.menuAba, naAba ? css.dentro : undefined)}>
              <div className={css.menuLinha}>
                <a
                  href={endereco(aba.id)}
                  onClick={aoEscolher}
                  className={cx(css.menuPai, noTopo ? css.atual : undefined)}
                  aria-current={noTopo ? "page" : undefined}
                >
                  <Icone aba={aba.id} />
                  <span className={css.menuNome}>{aba.nome}</span>
                  {rolando && <span className={css.vivoPonto} title="Tem jogo rolando" />}
                </a>
                {temSub && (
                  <button
                    type="button"
                    className={css.menuSeta}
                    aria-expanded={estaAberta}
                    aria-label={`${estaAberta ? "Fechar" : "Abrir"} os campeonatos de ${aba.nome}`}
                    onClick={() => setAberta(estaAberta ? null : aba.id)}
                  >
                    <svg viewBox="0 0 16 16" aria-hidden="true">
                      <path d="M6 3.5 10.5 8 6 12.5" />
                    </svg>
                  </button>
                )}
              </div>
              {estaAberta && (
                <ul className={css.menuSub}>
                  {agrupar(itens).map(g => (
                    <li key={g.regiao}>
                      <span className={css.menuRegiao}>{g.regiao}</span>
                      <ul>
                        {g.itens.map(i => {
                          const atual = naAba && rota.campeonato === slug(i.liga);
                          return (
                            <li key={i.liga}>
                              <a
                                href={endereco(aba.id, slug(i.liga))}
                                onClick={aoEscolher}
                                className={cx(css.menuCampeonato, atual ? css.atual : undefined)}
                                aria-current={atual ? "page" : undefined}
                              >
                                <span className={css.menuNome}>{i.curto}</span>
                                {i.aoVivo && (
                                  <span className={css.vivoPonto} title="Rolando agora" />
                                )}
                                <span className={css.menuN}>{i.n}</span>
                              </a>
                            </li>
                          );
                        })}
                      </ul>
                    </li>
                  ))}
                </ul>
              )}
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
