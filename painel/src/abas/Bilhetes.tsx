// Aba Bilhetes: simples e multiplas montadas com as chances do modelo, sem
// dinheiro - um jogo de pontos que testa as chances (modelo/bilhetes.py).
// Bilhete que bate vale 1/chance; com as chances certas, cada bilhete rende
// 1 ponto em media.

import { useBilhetes } from "../api/consultas";
import type { Bilhete, Bilhetes, Selecao } from "../api/tipos";
import { Carregando } from "../componentes/basicos";
import { abrirJogo } from "../componentes/ModalDoJogo";
import { pct, quando } from "../util/numeros";

const num = (v: number, casas = 1) => v.toFixed(casas).replace(".", ",");

const NOME_DA_SITUACAO = {
  aguardando: "aguardando", bateu: "bateu", nao_bateu: "não bateu",
  anulado: "anulado", anulada: "anulada",
} as const;

const MARCA = { aguardando: "…", bateu: "✓", nao_bateu: "✗", anulada: "–" } as const;

function Placar({ r }: { r: Bilhetes["resumo"] }) {
  if (!r.conferidos) {
    return (
      <div className="bl-placar">
        <p>{r.bilhetes
          ? `${r.bilhetes} ${r.bilhetes === 1 ? "bilhete esperando" : "bilhetes esperando"} os jogos.`
          : "Nenhum bilhete ainda. Peça no chat: \"monta 3 múltiplas de 3 jogos pra hoje\"."}</p>
      </div>
    );
  }
  const diferenca = r.pontos - r.pontos_esperados;
  // Dentro de um desvio para cada lado, a diferenca ainda e sorte.
  const leitura = Math.abs(diferenca) <= r.desvio
    ? "dentro do que a sorte explica"
    : diferenca > 0 ? "acima do esperado: o modelo pode estar pessimista"
      : "abaixo do esperado: o modelo pode estar otimista";
  return (
    <div className="bl-placar">
      <div className="bl-numeros">
        <div><b>{num(r.pontos)}</b><span>pontos de volta, de {num(r.pontos_esperados, 0)} colocados em {r.conferidos} bilhetes</span>
          <i>esperado {num(r.pontos_esperados)} ± {num(r.desvio)} · {leitura}</i></div>
        <div><b>{r.bateram}</b><span>bilhetes bateram</span>
          <i>esperado {num(r.bateram_esperado)}</i></div>
        <div><b>{r.selecoes_bateram}/{r.selecoes}</b><span>seleções bateram</span>
          <i>esperado {num(r.selecoes_esperado)}</i></div>
      </div>
      <p className="bl-explica">Bilhete que bate devolve os pontos colocados ÷ a chance
        combinada (10 pontos numa múltipla de 10% devolvem 100). Se as chances do modelo
        estiverem certas, cada bilhete devolve em média o que foi colocado, então o
        retorno tende ao total colocado.</p>
    </div>
  );
}

function LinhaDaSelecao({ s }: { s: Selecao }) {
  return (
    <li className={`bl-sel ${s.situacao}`}>
      <span className="bl-marca">{MARCA[s.situacao]}</span>
      <span className="bl-sel-texto">
        <button className="bl-jogo" onClick={() => abrirJogo(s.fixture_id)}>{s.jogo}</button>
        <span className="bl-mercado">{s.mercado}</span>
      </span>
      <span className="bl-prob">{pct(s.prob)}</span>
    </li>
  );
}

function CartaoDoBilhete({ b }: { b: Bilhete }) {
  const tipo = b.selecoes.length === 1 ? "simples" : `múltipla de ${b.selecoes.length}`;
  return (
    <div className={`bl-bilhete ${b.situacao}`}>
      <div className="bl-topo">
        <b>{b.nome}</b>
        <span className="bl-tipo">{tipo} · {quando(b.criado_em)}</span>
        <span className={`bl-situacao ${b.situacao}`}>{NOME_DA_SITUACAO[b.situacao]}</span>
      </div>
      <ul className="bl-selecoes">{b.selecoes.map((s, i) => <LinhaDaSelecao key={i} s={s} />)}</ul>
      <div className="bl-rodape">
        {b.chance != null && <>{num(b.valor, 0)} pontos · chance {pct(b.chance)} ·
          paga {num(1 / b.chance, 1)}x ({num(b.valor / b.chance, 1)})</>}
        {b.pontos != null && <b> · fez {num(b.pontos, 2)}</b>}
      </div>
      {b.comentario && <p className="bl-comentario">{b.comentario}</p>}
    </div>
  );
}

export function TelaBilhetes() {
  const { data, error } = useBilhetes();
  if (!data) return <Carregando erro={error} />;
  return (
    <>
      <Placar r={data.resumo} />
      <div className="bl-lista">
        {data.bilhetes.map((b, i) => <CartaoDoBilhete key={`${b.criado_em}-${i}`} b={b} />)}
      </div>
    </>
  );
}
