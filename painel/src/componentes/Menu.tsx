// O menu lateral em arvore: cada aba e, dentro dela, os campeonatos que ela
// tem agora, agrupados por regiao. No computador fica fixo a esquerda; no
// celular vira uma gaveta, aberta pelo botao do cabecalho (App.tsx).
//
// Os campeonatos saem dos mesmos dados que as abas usam (o TanStack Query
// guarda: nada e baixado duas vezes). Uma aba so mostra os campeonatos que
// tem hoje - o Ao vivo, so os que jogam hoje.

import { useMemo, useState, useEffect } from "react";
import { useDestaques, useJogos, useResultados, useRevisao } from "../api/consultas";
import type { AoVivo } from "../api/tipos";
import { ABAS, endereco, type IdDaAba, type Rota } from "../navegacao";
import { agrupar, nomeCurto, slug, type ItemDoMenu } from "../util/ligas";

const RODANDO = new Set(["1t", "intervalo", "2t"]);

function contar(ligas: string[], curtos: Map<string, string>, rolando?: Set<string>): ItemDoMenu[] {
  const n = new Map<string, number>();
  for (const liga of ligas) n.set(liga, (n.get(liga) ?? 0) + 1);
  return [...n].map(([liga, total]) => ({
    liga, curto: nomeCurto(liga, curtos.get(liga)), n: total, aoVivo: rolando?.has(liga),
  }));
}

// Os campeonatos de cada aba, e o nome curto de cada slug (para o
// cabecalho dizer "Jogos › Brasileirão Série A").
export function useCampeonatos(aoVivo?: AoVivo) {
  const { data: jogos } = useJogos();
  const { data: destaques } = useDestaques();
  const { data: resultados } = useResultados();
  const { data: revisao } = useRevisao();

  return useMemo(() => {
    const curtos = new Map((jogos ?? []).map(j => [j.league, j.league_curto]));
    const ligaDoJogo = new Map((jogos ?? []).map(j => [j.fixture_id, j.league]));
    const comDestaque = new Set((destaques?.destaques ?? []).map(d => d.fixture_id));
    const rolando = new Set((aoVivo?.jogos ?? []).filter(j => RODANDO.has(j.fase)).map(j => j.liga));

    const porAba: Partial<Record<IdDaAba, ItemDoMenu[]>> = {
      jogos: contar((jogos ?? []).map(j => j.league), curtos),
      destaques: contar([...comDestaque].map(id => ligaDoJogo.get(id)).filter((l): l is string => !!l), curtos),
      "ao-vivo": contar((aoVivo?.jogos ?? []).map(j => j.liga), curtos, rolando),
      resultados: (resultados?.campeonatos ?? []).map(c => ({
        liga: c.liga, curto: nomeCurto(c.liga, curtos.get(c.liga)),
        n: c.rodadas.reduce((a, r) => a + r.jogos.length, 0),
      })),
      revisao: (revisao?.ligas ?? []).map(l => ({
        liga: l.liga, curto: nomeCurto(l.liga, curtos.get(l.liga)), n: l.acumulado.jogos,
      })),
    };
    const nomes = new Map<string, string>();
    for (const itens of Object.values(porAba)) for (const i of itens ?? []) nomes.set(slug(i.liga), i.curto);
    return { porAba, nomes };
  }, [jogos, destaques, resultados, revisao, aoVivo]);
}

export function Menu({ rota, aoVivo, aoEscolher }: {
  rota: Rota;
  aoVivo?: AoVivo;
  aoEscolher: () => void;
}) {
  const { porAba } = useCampeonatos(aoVivo);
  // A aba em que a pessoa esta abre sozinha; as outras, no clique da seta.
  const [abertas, setAbertas] = useState<Set<IdDaAba>>(() => new Set([rota.aba]));
  useEffect(() => { setAbertas(a => (a.has(rota.aba) ? a : new Set([...a, rota.aba]))); }, [rota.aba]);
  const alternar = (id: IdDaAba) => setAbertas(a => {
    const nova = new Set(a);
    if (nova.has(id)) nova.delete(id); else nova.add(id);
    return nova;
  });

  return (
    <nav className="menu" aria-label="Seções do painel">
      <ul className="menu-abas">
        {ABAS.map(aba => {
          const itens = aba.porCampeonato ? porAba[aba.id] ?? [] : [];
          const aberta = abertas.has(aba.id) && itens.length > 0;
          const naAba = rota.aba === aba.id;
          const rolando = aba.id === "ao-vivo" && itens.some(i => i.aoVivo);
          return (
            <li key={aba.id} className={`menu-aba${naAba ? " dentro" : ""}`}>
              <div className="menu-linha">
                {itens.length > 0 ? (
                  <button className="menu-seta" aria-expanded={aberta}
                    aria-label={`${aberta ? "Fechar" : "Abrir"} os campeonatos de ${aba.nome}`}
                    onClick={() => alternar(aba.id)}>
                    <span aria-hidden="true">{aberta ? "▾" : "▸"}</span>
                  </button>
                ) : <span className="menu-seta vazia" />}
                <a href={endereco(aba.id)} onClick={aoEscolher}
                  className={naAba && !rota.campeonato ? "atual" : ""}
                  aria-current={naAba && !rota.campeonato ? "page" : undefined}>
                  {aba.nome}
                  {rolando && <span className="vivo-ponto" title="Tem jogo rolando" />}
                </a>
              </div>
              {aberta && (
                <ul className="menu-grupos">
                  {agrupar(itens).map(g => (
                    <li key={g.regiao}>
                      <span className="menu-regiao">{g.regiao}</span>
                      <ul>
                        {g.itens.map(i => {
                          const atual = naAba && rota.campeonato === slug(i.liga);
                          return (
                            <li key={i.liga}>
                              <a href={endereco(aba.id, slug(i.liga))} onClick={aoEscolher}
                                className={`menu-campeonato${atual ? " atual" : ""}`}
                                aria-current={atual ? "page" : undefined}>
                                <span className="menu-nome">{i.curto}</span>
                                {i.aoVivo && <span className="vivo-ponto" title="Rolando agora" />}
                                <span className="menu-n">{i.n}</span>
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
