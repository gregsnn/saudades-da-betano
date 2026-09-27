// Aba Bilhetes: simples e multiplas montadas com as chances do modelo, sem
// dinheiro - um jogo de pontos que testa as chances (modelo/bilhetes.py).
// Bilhete que bate devolve valor/chance; com as chances certas, cada um
// devolve em media o que foi colocado. Os do dia saem sozinhos do pipeline
// (modelo/bilhetes_automaticos.py), uma estrategia por bilhete.

import { useAoVivo, useBilhetes } from "../api/consultas";
import type {
  Bilhete, Bilhetes, FamiliaDeMercado, JogoAoVivo, PlacarDaEstrategia, Selecao,
} from "../api/tipos";
import { type Avaliacao, avaliar } from "../util/conferir";
import { useState } from "react";
import { Carregando, Escolha } from "../componentes/basicos";
import { GraficoDeCalibracao } from "../componentes/GraficoDeCalibracao";
import { abrirJogo } from "../componentes/ModalDoJogo";
import { pct, quando } from "../util/numeros";

const num = (v: number, casas = 1) => v.toFixed(casas).replace(".", ",");

function rotuloDoDia(dia: string) {
  const [ano, mes, d] = dia.split("-");
  return `${d}/${mes}/${ano}`;
}

const NOME_DA_SITUACAO = {
  aguardando: "aguardando", bateu: "bateu", nao_bateu: "não bateu",
  anulado: "anulado", anulada: "anulada",
} as const;

const MARCA = { aguardando: "…", bateu: "✓", nao_bateu: "✗", anulada: "–" } as const;

// A banca: o placar que atravessa os dias (modelo/bilhetes.aplicar_banca).
function Banca({ b }: { b: Bilhetes["banca"] }) {
  if (!b) return null;
  const dias = b.historico.slice(-30);
  const teto = Math.max(b.maior, b.piso * 2);
  const largura = 240, altura = 48, passo = dias.length > 1 ? largura / (dias.length - 1) : 0;
  const y = (v: number) => altura - 4 - ((v - b.piso) / (teto - b.piso || 1)) * (altura - 8);
  const pontos = dias.map((d, i) => `${(i * passo).toFixed(1)},${y(d.banca).toFixed(1)}`).join(" ");
  return (
    <div className="bl-banca">
      <div className="bl-banca-numero">
        <span>Banca</span>
        <b>{num(b.atual)}</b>
        <i>piso {num(b.piso, 0)} · maior {num(b.maior)} · perder custa {b.multiplicador_da_perda}x o valor</i>
      </div>
      {dias.length > 1 && (
        <svg className="bl-banca-linha" viewBox={`-4 0 ${largura + 8} ${altura}`} role="img"
          aria-label={`Banca nos últimos ${dias.length} dias`}>
          <line x1={0} x2={largura} y1={y(b.piso)} y2={y(b.piso)} className="piso" />
          <polyline points={pontos} />
          {dias.map((d, i) => (
            <circle key={d.dia} cx={i * passo} cy={y(d.banca)} r={2.5}>
              <title>{`${d.dia}: ${num(d.banca)}`}</title>
            </circle>
          ))}
        </svg>
      )}
    </div>
  );
}

function Placar({ r }: { r: Bilhetes["resumo"] }) {
  if (!r.conferidos) {
    return (
      <div className="bl-placar">
        <p>{r.bilhetes
          ? `${r.bilhetes} ${r.bilhetes === 1 ? "bilhete esperando" : "bilhetes esperando"} os jogos.`
          : "Nenhum bilhete ainda. O pipeline monta os do dia sozinho depois das 6h."}</p>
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

// Das selecoes que falharam, quantas foram azar e quantas leitura errada
// (pelo xG do jogo): somado por meses, e o que separa zebra de calculo errado.
function Falhas({ f }: { f: Bilhetes["resumo"]["falhas"] }) {
  if (!f) return null;
  const total = f.azar + f.leitura + f.indefinido + f.sem_xg;
  if (!total) return null;
  return (
    <p className="bl-falhas">
      Das {total} seleções que falharam: <b className="bl-azar">{f.azar} azar</b> (o xG
      deu razão ao modelo), <b className="bl-leitura">{f.leitura} leitura errada</b> (o
      jogo foi outro), {f.indefinido} equilibradas e {f.sem_xg} sem xG para dizer.
    </p>
  );
}

// O veredito so sai depois de 30 conferencias e fora de dois desvios
// (modelo/bilhetes._veredito): antes disso, e so rodizio.
const TEXTO_DO_VEREDITO = {
  aprendendo: "aprendendo (menos de 30)",
  "dentro do esperado": "dentro do esperado",
  acima: "acima do esperado",
  abaixo: "abaixo do esperado",
} as const;

function Veredito({ v }: { v?: keyof typeof TEXTO_DO_VEREDITO | null }) {
  const valor = v ?? "aprendendo";
  return <span className={`bl-veredito ${valor.replace(/ /g, "-")}`}>{TEXTO_DO_VEREDITO[valor]}</span>;
}

// Todos os mercados conferidos do banco, por familia: onde o modelo erra.
function Familias({ lista }: { lista?: FamiliaDeMercado[] }) {
  if (!lista?.length) return null;
  return (
    <div className="bl-estrategias">
      <table>
        <thead><tr><th>Família de mercado</th><th>Mercados</th><th>Previsto</th><th>Aconteceu</th><th>Situação</th></tr></thead>
        <tbody>
          {lista.map(f => (
            <tr key={f.familia}>
              <td>{f.familia}</td>
              <td className="num">{f.mercados}</td>
              <td className="num">{pct(f.previsto)}</td>
              <td className="num">{pct(f.aconteceu)}</td>
              <td><Veredito v={f.veredito} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// O placar de "errar so o esperado": cada selecao de cada bilhete, por
// faixa de chance - o que o sistema disse contra o que bateu. Na diagonal,
// cada erro foi um erro previsto.
function ErrarOEsperado({ faixas }: { faixas?: Bilhetes["resumo"]["faixas"] }) {
  if (!faixas?.length) return null;
  return (
    <div className="bl-calibracao">
      <GraficoDeCalibracao
        titulo="Errar só o esperado: cada seleção, o que o sistema disse contra o que bateu"
        pontos={faixas.map(f => ({
          rotulo: f.faixa, previsto: f.previsto, aconteceu: f.bateu, jogos: f.selecoes,
        }))} />
      <p className="bl-explica">Na diagonal, as chances estão certas: das seleções de 70%,
        umas 70% batem; das de 10%, uma em dez. Acima dela, o sistema foi tímido; abaixo,
        confiante demais. Faixa com menos de 30 seleções ainda é sorteio.</p>
    </div>
  );
}

function Estrategias({ lista }: { lista?: PlacarDaEstrategia[] }) {
  const fechadas = (lista ?? []).filter(e => e.conferidos > 0);
  if (!fechadas.length) return null;
  return (
    <div className="bl-estrategias">
      <table>
        <thead><tr><th>Estratégia</th><th>Bilhetes</th><th>Bateram</th><th>Colocado</th><th>Voltou</th><th>Situação</th></tr></thead>
        <tbody>
          {fechadas.map(e => (
            <tr key={e.estrategia}>
              <td>{e.estrategia}</td>
              <td className="num">{e.conferidos}</td>
              <td className="num">{e.bateram} <i>de {num(e.bateram_esperado)} esperados</i></td>
              <td className="num">{num(e.pontos_esperados, 0)}</td>
              <td className={`num ${e.pontos >= e.pontos_esperados ? "bl-acima" : "bl-abaixo"}`}>{num(e.pontos)}</td>
              <td><Veredito v={e.veredito} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// Os jogos de hoje do ao vivo, por fixture_id: o que a conferencia
// provisoria le (o mesmo retrato da aba Ao vivo, relido a cada 30 s).
type JogosAoVivo = Map<number, JogoAoVivo>;

const MARCA_PROVISORIA = { bateu: "✓", caiu: "✗", batendo: "●", faltando: "○", sem_dado: "…" } as const;

// A selecao ainda sem conferencia oficial, com o jogo no ao vivo: como esta.
function provisoria(s: Selecao, jogos: JogosAoVivo): [Avaliacao, JogoAoVivo] | null {
  if (s.situacao !== "aguardando") return null;
  const jogo = jogos.get(s.fixture_id);
  const av = jogo && avaliar(s.chave, jogo);
  return jogo && av ? [av, jogo] : null;
}

function LinhaDaSelecao({ s, jogos }: { s: Selecao; jogos: JogosAoVivo }) {
  const agora = provisoria(s, jogos);
  const [av, jogo] = agora ?? [null, null];
  return (
    <li className={`bl-sel ${av ? `prov-${av.estado}` : s.situacao}`}>
      <span className="bl-marca">{av ? MARCA_PROVISORIA[av.estado] : MARCA[s.situacao]}</span>
      {/* Jogo e mercado numa linha so, com "..." e o texto inteiro no title:
          todos os cards ficam do mesmo jeito, sem um virar paredao. */}
      <span className="bl-sel-texto">
        <button className="bl-jogo" title={s.jogo} onClick={() => abrirJogo(s.fixture_id)}>{s.jogo}</button>
        <span className="bl-mercado" title={s.aproximada
          ? `${s.mercado} (cartão ou escanteio junto: chance multiplicada e corrigida pelo quanto andam juntos, medido em 15 mil jogos)` : s.mercado}>
          {s.roteiro && <b className="bl-roteiro">{s.roteiro}: </b>}
          {s.aproximada && <i className="bl-aprox">~ </i>}{s.mercado}</span>
        {s.motivo && <span className={`bl-motivo ${s.motivo_tipo ?? ""}`} title={s.motivo}>{s.motivo}</span>}
        {av && jogo && (
          <span className={`bl-vivo ${av.estado}`}
            title="Provisório, pelo ao vivo: a conferência oficial vem com o pipeline">
            {jogo.fase === "fim" ? "fim" : jogo.minuto} · {jogo.placar[0]}x{jogo.placar[1]} · {av.texto}
          </span>
        )}
      </span>
      <span className="bl-prob">{pct(s.prob)}</span>
    </li>
  );
}

// O bilhete ainda sem conferencia oficial: ja caiu ou ja bateu pelo ao vivo?
function situacaoProvisoria(b: Bilhete, jogos: JogosAoVivo) {
  if (b.situacao !== "aguardando") return null;
  const estados = b.selecoes.map(s =>
    s.situacao === "anulada" ? "bateu"
      : s.situacao === "bateu" ? "bateu"
        : s.situacao === "nao_bateu" ? "caiu"
          : provisoria(s, jogos)?.[0].estado ?? "esperando");
  if (estados.includes("caiu")) return "caiu";
  if (estados.every(e => e === "bateu")) return "bateu";
  return null;
}

function CartaoDoBilhete({ b, jogos }: { b: Bilhete; jogos: JogosAoVivo }) {
  const tipo = b.selecoes.length === 1 ? "simples" : `múltipla de ${b.selecoes.length}`;
  const provisorio = situacaoProvisoria(b, jogos);
  return (
    <div className={`bl-bilhete ${provisorio ? (provisorio === "bateu" ? "bateu" : "nao_bateu") : b.situacao}`}>
      <div className="bl-topo">
        <b className="bl-nome" title={b.nome}>{b.nome}</b>
        {b.tipo && <span className={`bl-selo ${b.tipo}`}>{b.tipo === "ao_vivo" ? "ao vivo" : b.tipo}</span>}
        {provisorio
          ? <span className={`bl-situacao ${provisorio === "bateu" ? "bateu" : "nao_bateu"}`}
              title="Pelo ao vivo; a conferência oficial vem com o pipeline">
              {provisorio === "bateu" ? "bateu" : "caiu"} (provisório)</span>
          : <span className={`bl-situacao ${b.situacao}`}>{NOME_DA_SITUACAO[b.situacao]}</span>}
      </div>
      <div className="bl-sub">{tipo} · {b.origem === "automatico" ? "automático" : "à mão"} · {quando(b.criado_em)}</div>
      <ul className="bl-selecoes">{b.selecoes.map((s, i) => <LinhaDaSelecao key={i} s={s} jogos={jogos} />)}</ul>
      {b.comentario && <p className="bl-comentario" title={b.comentario}>{b.comentario}</p>}
      {/* Cada informacao do rodape e um bloco que nao quebra no meio. */}
      <div className="bl-rodape">
        {b.chance != null && <>
          <span>{num(b.valor, 0)} pontos</span>
          <span>chance {pct(b.chance)}</span>
          <span>paga <b>{num(1 / b.chance, 1)}x</b> ({num(b.valor / b.chance, 1)})</span>
        </>}
        {b.pontos != null && <span>fez <b>{num(b.pontos, 1)}</b></span>}
        {b.situacao === "nao_bateu" && b.falharam === 1 && <span>caiu por uma</span>}
        {b.movimento != null && b.situacao !== "aguardando" && (
          <span className={b.movimento >= 0 ? "bl-acima" : "bl-abaixo"}>
            banca {b.movimento >= 0 ? "+" : ""}{num(b.movimento)}</span>
        )}
        {!b.da_banca && <span className="bl-piso" title="A banca estava no piso: o valor não saiu dela">no piso</span>}
      </div>
    </div>
  );
}

// Com dezenas de bilhetes por dia, a lista se filtra por dia e por tipo.
const TIPOS = [
  ["todos", "Todos"], ["simples", "Simples"], ["segura", "Múltiplas seguras"],
  ["arriscada", "Múltiplas bingo"], ["ao_vivo", "Ao vivo"], ["manual", "À mão"],
] as const;

function passaNoTipo(b: Bilhete, tipo: string) {
  if (tipo === "todos") return true;
  if (tipo === "manual") return b.origem === "manual";
  return b.tipo === tipo;
}

export function TelaBilhetes() {
  const [dia, setDia] = useState<string>("");
  const [tipo, setTipo] = useState<string>("todos");
  const { data, error } = useBilhetes();
  // O mesmo retrato da aba Ao vivo (ja relido a cada 30 s pelo App).
  const aoVivo = useAoVivo();
  const jogos: JogosAoVivo = new Map((aoVivo.data?.jogos ?? []).map(j => [j.id, j]));
  const dias = [...new Set((data?.bilhetes ?? []).map(b => b.dia))].sort().reverse();
  // Sem escolha, o dia mais novo (o de hoje, quando ja tem bilhete).
  const diaEscolhido = dia || dias[0] || "";
  const visiveis = (data?.bilhetes ?? []).filter(
    b => b.dia === diaEscolhido && passaNoTipo(b, tipo));
  if (!data) return <section><Carregando erro={error} /></section>;
  // Dentro de <section>: a mesma largura (ate 1180px) e margem das outras abas.
  return (
    <section className="bl">
      <Banca b={data.banca} />
      <Placar r={data.resumo} />
      <Falhas f={data.resumo.falhas} />
      <ErrarOEsperado faixas={data.resumo.faixas} />
      <Estrategias lista={data.estrategias} />
      <Familias lista={data.familias} />
      <div className="bl-filtros">
        <Escolha valor={diaEscolhido} opcoes={dias.map(d => [d, rotuloDoDia(d)] as const)}
          aoTrocar={setDia} />
        <Escolha valor={tipo} opcoes={TIPOS} aoTrocar={setTipo} />
        <span className="bl-contagem">
          {visiveis.length} {visiveis.length === 1 ? "bilhete" : "bilhetes"}</span>
      </div>
      <div className="bl-lista">
        {visiveis.map((b, i) => <CartaoDoBilhete key={`${b.criado_em}-${i}`} b={b} jogos={jogos} />)}
      </div>
    </section>
  );
}
