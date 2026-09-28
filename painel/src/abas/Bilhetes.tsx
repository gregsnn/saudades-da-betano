// Aba Bilhetes: simples e multiplas montadas com as chances do modelo, sem
// dinheiro - um jogo de pontos que testa as chances (modelo/bilhetes.py).
// Bilhete que bate devolve valor/chance; com as chances certas, cada um
// devolve em media o que foi colocado. Os do dia saem sozinhos do pipeline
// (modelo/bilhetes_automaticos.py), uma estrategia por bilhete.

import { useState } from "react";
import { useAoVivo, useBilhetes, useJogos } from "../api/consultas";
import type { Bilhete, Bilhetes, FamiliaDeMercado, PlacarDaEstrategia } from "../api/tipos";
import { Carregando, Escolha } from "../componentes/basicos";
import { EsqueletoDeBilhetes } from "../componentes/Esqueletos";
import { CartaoDoBilhete, type JogosAoVivo, type JogosPrevistos, faseDoBilhete, type FaseDoBilhete, quandoSeDecidiu } from "../componentes/CartaoDoBilhete";
import { GraficoDeCalibracao } from "../componentes/GraficoDeCalibracao";
import { Mosaico } from "../componentes/Mosaico";
import { pct } from "../util/numeros";

const num = (v: number, casas = 1) => v.toFixed(casas).replace(".", ",");

function rotuloDoDia(dia: string) {
  const [ano, mes, d] = dia.split("-");
  return `${d}/${mes}/${ano}`;
}

// A banca: o termometro do modelo (modelo/bilhetes.aplicar_banca). Cada
// bilhete aposta uma fracao da banca do dia e, se bate, volta pela chance do
// proprio modelo: com o modelo calibrado ela anda em volta do comeco.
function leituraDaBanca(b: NonNullable<Bilhetes["banca"]>) {
  const variacao = (b.atual - b.inicial) / b.inicial;
  if (Math.abs(variacao) < 0.01) return "Em volta do começo: até aqui o modelo acerta o que promete.";
  return variacao > 0
    ? "Acima do começo: até aqui o modelo acertou mais do que prometeu."
    : "Abaixo do começo: até aqui o modelo prometeu mais do que acertou.";
}

function Banca({ b }: { b: Bilhetes["banca"] }) {
  if (!b) return null;
  const dias = b.historico.slice(-30);
  const menor = Math.min(b.menor, b.inicial), maior = Math.max(b.maior, b.inicial);
  const folga = Math.max((maior - menor) * 0.15, b.inicial * 0.01);
  const piso = menor - folga, teto = maior + folga;
  const largura = 240, altura = 48, passo = dias.length > 1 ? largura / (dias.length - 1) : 0;
  const y = (v: number) => altura - 4 - ((v - piso) / (teto - piso)) * (altura - 8);
  const pontos = dias.map((d, i) => `${(i * passo).toFixed(1)},${y(d.banca).toFixed(1)}`).join(" ");
  return (
    <div className="bl-banca">
      <div className="bl-banca-numero">
        <span>Banca</span>
        <b>{num(b.atual)}</b>
        <i>começou em {num(b.inicial, 0)} · maior {num(b.maior)} · menor {num(b.menor)} ·
          cada bilhete aposta {num(b.fracao * 100, 1)}% da banca do dia</i>
        <i>{leituraDaBanca(b)}</i>
      </div>
      {dias.length > 1 && (
        <svg className="bl-banca-linha" viewBox={`-4 0 ${largura + 8} ${altura}`} role="img"
          aria-label={`Banca nos últimos ${dias.length} dias`}>
          <line x1={0} x2={largura} y1={y(b.inicial)} y2={y(b.inicial)} className="piso" />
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
        <thead><tr><th>Selo</th><th>Bilhetes</th><th>Bateram</th><th>Colocado</th><th>Voltou</th><th>Situação</th></tr></thead>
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

// Com dezenas de bilhetes por dia, a lista se filtra por dia e por tipo.
const TIPOS = [
  ["todos", "Todos"], ["simples", "Simples"], ["segura", "Múltiplas"],
  ["arriscada", "Múltiplas bingo"], ["ao_vivo", "Ao vivo"], ["manual", "À mão"],
] as const;

// A altura de um card de bilhete, estimada pelo que ele mostra: cada jogo,
// cada passo, o roteiro e o motivo da falha (Mosaico so precisa da proporcao).
function pesoDoBilhete(b: Bilhete) {
  return 140 + b.selecoes.reduce((soma, s) => soma + 110
    + 52 * s.chave.split("+").length + (s.roteiro ? 24 : 0) + (s.motivo ? 48 : 0), 0);
}

// As secoes da lista, como as da aba Ao vivo.
// Os encerrados logo depois dos que estao rolando: o bilhete que acabou de
// fechar fica a vista, em vez de ir para o fim da pagina.
const SECOES: [FaseDoBilhete, string][] = [
  ["rolando", "Em andamento"],
  ["decidido", "Encerrados"],
  ["esperando", "Ainda não começaram"],
];

const inicios = (b: Bilhete) => b.selecoes.map(s => Date.parse(s.inicio));

// A ordem de cada secao - e o mosaico preenche da esquerda para a direita,
// entao os primeiros ficam na faixa de cima: rolando e encerrados, o mais
// recente primeiro (o jogo que comecou por ultimo; o bilhete que se decidiu
// por ultimo); os que nao comecaram, o proximo a comecar primeiro.
function ordem(fase: FaseDoBilhete, jogos: JogosAoVivo) {
  return (x: Bilhete, y: Bilhete) => {
    if (fase === "esperando") return Math.min(...inicios(x)) - Math.min(...inicios(y));
    if (fase === "rolando") {
      // Os ao vivo primeiro: decidem em minutos (batem ou caem rapido) e
      // precisam estar a vista; entre eles, o montado por ultimo em cima.
      const vivo = (b: Bilhete) => (b.tipo === "ao_vivo" ? 0 : 1);
      return vivo(x) - vivo(y)
        || (vivo(x) === 0 ? y.criado_em.localeCompare(x.criado_em) : 0)
        || Math.max(...inicios(y)) - Math.max(...inicios(x));
    }
    return quandoSeDecidiu(y, jogos) - quandoSeDecidiu(x, jogos)
      || y.criado_em.localeCompare(x.criado_em);
  };
}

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
  // Os escudos e nomes curtos, dos jogos que o painel ainda tem.
  const previstos: JogosPrevistos = new Map(
    (useJogos().data ?? []).map(j => [j.fixture_id, j]));
  const dias = [...new Set((data?.bilhetes ?? []).map(b => b.dia))].sort().reverse();
  // Sem escolha, o dia mais novo (o de hoje, quando ja tem bilhete).
  const diaEscolhido = dia || dias[0] || "";
  const visiveis = (data?.bilhetes ?? []).filter(
    b => b.dia === diaEscolhido && passaNoTipo(b, tipo));
  if (!data) return <section><Carregando erro={error} esqueleto={<EsqueletoDeBilhetes />} /></section>;
  // Dentro de <section>: a largura das abas de cards (app.css, .larga).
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
      {SECOES.map(([fase, titulo]) => {
        const lista = visiveis
          .filter(b => faseDoBilhete(b, jogos) === fase)
          .sort(ordem(fase, jogos));
        if (!lista.length) return null;
        return (
          <div key={fase}>
            <div className="av-grupo">{titulo} · {lista.length}</div>
            <Mosaico itens={lista} chave={b => `${b.criado_em}-${visiveis.indexOf(b)}`}
              peso={pesoDoBilhete} recomeco={`${diaEscolhido}|${tipo}`}
              render={b => <CartaoDoBilhete b={b} jogos={jogos} previstos={previstos} />} />
          </div>
        );
      })}
    </section>
  );
}
