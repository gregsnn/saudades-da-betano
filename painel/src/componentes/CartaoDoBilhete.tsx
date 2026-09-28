// O card de um bilhete, do jeito que um site de apostas mostra um "criar
// aposta": o nome e quanto paga no topo; cada jogo com os escudos, os times
// um embaixo do outro e o placar ao vivo; cada condicao como um passo da
// linha do tempo - a linha em destaque ("Menos de 4.5") e o mercado embaixo
// ("Total de gols") -, com o estado de cada passo e a contagem ao vivo ao
// lado; e, no rodape, os pontos e quanto volta se bater.

import type { Bilhete, JogoAoVivo, JogoDaLista, Selecao } from "../api/tipos";
import { type Estado, avaliar, contagem, umaParte } from "../util/conferir";
import { hora, pct } from "../util/numeros";
import { type Passo, passos } from "../util/passos";
import { abrirJogo } from "./ModalDoJogo";

export type JogosAoVivo = Map<number, JogoAoVivo>;
export type JogosPrevistos = Map<number, JogoDaLista>;

const num = (v: number, casas = 1) => v.toFixed(casas).replace(".", ",");

// O selo do card: a forma do bilhete e o nivel, pela chance dele - a mesma
// escada dos nomes (modelo/bilhetes.RENOMEADOS): barbada 60%+, equilibrada
// 40% a 60%, zebra 15% a 40%, bingo abaixo de 15%.
const FORMA = {
  simples: "simples", segura: "múltipla", arriscada: "múltipla", ao_vivo: "ao vivo",
} as const;

function nivel(chance: number) {
  if (chance >= 0.6) return "barbada";
  if (chance >= 0.4) return "equilibrada";
  if (chance >= 0.15) return "zebra";
  return "bingo";
}

// O estado de cada passo: a conferencia oficial da selecao, quando ja veio;
// senao, a provisoria pelo ao vivo; senao, esperando.
type EstadoDoPasso = Estado | "esperando" | "anulada";

function estadoDoPasso(s: Selecao, p: Passo, jogo?: JogoAoVivo): EstadoDoPasso {
  if (s.situacao === "anulada") return "anulada";
  if (s.situacao === "bateu") return "bateu";
  if (jogo && jogo.fase !== "antes" && jogo.fase !== "adiado") {
    const av = umaParte(p.chave, jogo);
    if (av.estado !== "sem_dado") return av.estado;
  }
  return s.situacao === "nao_bateu" ? "caiu" : "esperando";
}

// Quanto ja saiu da estatistica do passo (escanteios, cartoes...), ao vivo.
export function contagemDoPasso(p: Passo, jogo?: JogoAoVivo) {
  if (!jogo || !p.familia || jogo.fase === "antes") return null;
  const par = contagem(jogo, p.familia);
  if (!par) return null;
  return p.quem === "casa" ? par[0] : p.quem === "fora" ? par[1] : par[0] + par[1];
}

// Quanto ja saiu da linha, numa barra, como nas casas: "5 de 6" enchendo
// ate o alvo. No "mais de", verde quando chega; no "menos de", vermelho
// quando estoura.
const NOME_DA_CONTA: Record<string, string> = {
  escanteios: "escanteios", cartoes: "amarelos", chutes: "chutes",
  chutes_no_gol: "no gol", faltas: "faltas", defesas: "defesas",
};

export function BarraDaLinha({ p, n }: { p: Passo; n: number }) {
  if (!p.alvo) return null;
  const chegou = n >= p.alvo;
  const estado = p.mais ? (chegou ? "bateu" : "") : (chegou ? "caiu" : "dentro");
  const texto = p.mais
    ? `${Math.min(n, p.alvo)} de ${p.alvo}`
    : chegou ? `${n}, passou de ${p.alvo - 1}` : `${n} de no máximo ${p.alvo - 1}`;
  return (
    <span className={`bt-barra ${estado}`} title={`${p.mercado}: ${n} até agora`}>
      <span className="bt-barra-trilho">
        <span className="bt-barra-cheia" style={{ width: `${Math.min(n / p.alvo, 1) * 100}%` }} />
      </span>
      <span className="bt-barra-texto">{texto} {NOME_DA_CONTA[p.familia ?? ""] ?? ""}</span>
    </span>
  );
}

function PassoDoBilhete({ s, p, jogo }: { s: Selecao; p: Passo; jogo?: JogoAoVivo }) {
  const estado = estadoDoPasso(s, p, jogo);
  const n = contagemDoPasso(p, jogo);
  return (
    <li className={`bt-passo ${estado}`}>
      <span className="bt-ponto" aria-label={estado} />
      <div className="bt-passo-texto">
        <b>{p.linha}</b>
        <span>{p.mercado}</span>
        {n !== null && <BarraDaLinha p={p} n={n} />}
      </div>
    </li>
  );
}

// O escudo, ou a inicial do time num circulo quando nao ha escudo (ou ele
// nao carrega): a coluna tem sempre o mesmo tamanho, e os nomes alinham.
export function Brasao({ url, nome }: { url?: string | null; nome: string }) {
  if (!url) return <span className="bt-brasao vazio" aria-hidden="true">{nome.slice(0, 1)}</span>;
  return (
    <img className="bt-brasao" src={url} alt="" loading="lazy"
      onError={e => {
        const vazio = document.createElement("span");
        vazio.className = "bt-brasao vazio";
        vazio.textContent = nome.slice(0, 1);
        e.currentTarget.replaceWith(vazio);
      }} />
  );
}

export function Relogio({ jogo, inicio }: { jogo?: JogoAoVivo; inicio: string }) {
  if (!jogo || jogo.fase === "antes") return <span className="bt-hora">{hora(inicio)}</span>;
  if (jogo.fase === "fim") return <span className="bt-hora">Fim</span>;
  if (jogo.fase === "intervalo") return <span className="bt-vivo">Intervalo</span>;
  return <span className="bt-vivo"><i aria-hidden="true">⚡</i>{jogo.minuto}</span>;
}

function JogoDoBilhete({ s, jogo, previsto }: {
  s: Selecao; jogo?: JogoAoVivo; previsto?: JogoDaLista;
}) {
  const [casaNome, foraNome] = s.jogo.split(" x ");
  const casa = previsto?.home_short ?? casaNome ?? s.jogo;
  const fora = previsto?.away_short ?? foraNome ?? "";
  const [escudoCasa, escudoFora] = s.escudos
    ?? [previsto?.home_crest ?? null, previsto?.away_crest ?? null];
  const lista = passos(s.chave, casa, fora);
  const placar = jogo && jogo.fase !== "antes" ? jogo.placar : null;
  return (
    <section className={`bt-jogo ${s.situacao}`}>
      <button className="bt-confronto" onClick={() => abrirJogo(s.fixture_id)}
        title="Ver o jogo">
        <span className="bt-times">
          <span><Brasao url={escudoCasa} nome={casa} />{casa}</span>
          <span><Brasao url={escudoFora} nome={fora} />{fora}</span>
        </span>
        <span className="bt-placar">
          <Relogio jogo={jogo} inicio={s.inicio} />
          {placar && <span className="bt-gols"><b>{placar[0]}</b><b>{placar[1]}</b></span>}
        </span>
      </button>
      {s.roteiro && <div className="bt-roteiro">{s.roteiro}</div>}
      <ol className="bt-passos">
        {lista.map(p => <PassoDoBilhete key={p.chave} s={s} p={p} jogo={jogo} />)}
      </ol>
      <div className="bt-rodape-jogo">
        <span>{pct(s.prob)}{s.aproximada && (
          <i title="Cartão ou escanteio junto: chance multiplicada e corrigida pelo
            quanto andam juntos, medido em 15 mil jogos"> ~</i>)}</span>
        {s.ao_vivo && <span>montado aos {s.ao_vivo.minuto}', {s.ao_vivo.placar[0]}x{s.ao_vivo.placar[1]}</span>}
      </div>
      {s.motivo && <p className={`bt-motivo ${s.motivo_tipo ?? ""}`}>{s.motivo}</p>}
    </section>
  );
}

// O bilhete ainda sem conferencia oficial: ja caiu ou ja bateu pelo ao vivo?
export function situacaoProvisoria(b: Bilhete, jogos: JogosAoVivo) {
  if (b.situacao !== "aguardando") return null;
  const estados = b.selecoes.map(s => {
    if (s.situacao === "anulada" || s.situacao === "bateu") return "bateu";
    if (s.situacao === "nao_bateu") return "caiu";
    const jogo = jogos.get(s.fixture_id);
    return (jogo && avaliar(s.chave, jogo)?.estado) ?? "esperando";
  });
  if (estados.includes("caiu")) return "caiu";
  if (estados.every(e => e === "bateu")) return "bateu";
  return null;
}

// Em que pe o bilhete esta: decidido (oficial, ou provisorio pelo ao vivo:
// ja deu green ou red), rolando (algum jogo ja comecou) ou esperando (nenhum
// comecou). Sem o jogo no ao vivo, vale o horario marcado.
export type FaseDoBilhete = "decidido" | "rolando" | "esperando";

export function faseDoBilhete(b: Bilhete, jogos: JogosAoVivo, agora = Date.now()): FaseDoBilhete {
  if (b.situacao !== "aguardando" || situacaoProvisoria(b, jogos)) return "decidido";
  const comecou = b.selecoes.some(s => {
    const jogo = jogos.get(s.fixture_id);
    return jogo ? jogo.fase !== "antes" : Date.parse(s.inicio) <= agora;
  });
  return comecou ? "rolando" : "esperando";
}

// O que o bilhete faz na banca: o oficial, depois da conferencia do
// pipeline; antes dela, o que vai fazer pela conferencia provisoria; e,
// com o jogo ainda indefinido, "em jogo".
function movimentoNaTela(b: Bilhete, provisorio: "bateu" | "caiu" | null, paga: number | null) {
  const sinal = (v: number) => `${v >= 0 ? "+" : "−"}${num(Math.abs(v), 2)}`;
  if (b.movimento != null) return sinal(b.movimento);
  if (provisorio && b.aposta != null) {
    const vai = provisorio === "bateu" && paga ? b.aposta * paga - b.aposta : -b.aposta;
    return `${sinal(vai)} (provisório)`;
  }
  return "em jogo";
}

// Quando o bilhete se decidiu (aproximado pelo horario dos jogos): se caiu,
// o inicio do primeiro jogo que o derrubou; se bateu, o do ultimo jogo.
export function quandoSeDecidiu(b: Bilhete, jogos: JogosAoVivo) {
  const inicios = (lista: Selecao[]) => lista.map(s => Date.parse(s.inicio));
  const caidas = b.selecoes.filter(s => {
    if (s.situacao === "nao_bateu") return true;
    const jogo = jogos.get(s.fixture_id);
    return !!jogo && avaliar(s.chave, jogo)?.estado === "caiu";
  });
  return caidas.length ? Math.min(...inicios(caidas)) : Math.max(...inicios(b.selecoes));
}

export function CartaoDoBilhete({ b, jogos, previstos }: {
  b: Bilhete; jogos: JogosAoVivo; previstos: JogosPrevistos;
}) {
  const provisorio = situacaoProvisoria(b, jogos);
  const classe = provisorio ? (provisorio === "bateu" ? "bateu" : "nao_bateu") : b.situacao;
  const situacao = provisorio
    ? `${provisorio === "bateu" ? "Bateu" : "Caiu"} (provisório)`
    : b.situacao === "aguardando" && faseDoBilhete(b, jogos) === "rolando" ? "Em andamento"
    : { aguardando: "Aguardando", bateu: "Bateu", nao_bateu: "Não bateu", anulado: "Anulado" }[b.situacao];
  const paga = b.chance ? 1 / b.chance : null;
  return (
    <article className={`bt ${classe}${faseDoBilhete(b, jogos) === "rolando" ? " rolando" : ""}`}>
      <header className="bt-topo">
        <span className="bt-bola" aria-hidden="true">⚽</span>
        <b className="bt-nome" title={b.estrategia ?? b.nome}>{b.titulo ?? b.estrategia ?? b.nome}</b>
        {b.chance != null && (
          <span className={`bt-tipo ${nivel(b.chance)}`}>
            {b.tipo ? FORMA[b.tipo] : b.selecoes.length > 1 ? "múltipla" : "simples"}
            {" · "}{nivel(b.chance)}</span>
        )}
        {paga && <span className="bt-odd" title="Quanto paga: 1 ÷ a chance">{num(paga, 2)}</span>}
      </header>
      {b.selecoes.map((s, i) => (
        <JogoDoBilhete key={i} s={s} jogo={jogos.get(s.fixture_id)}
          previsto={previstos.get(s.fixture_id)} />
      ))}
      <footer className="bt-rodape">
        <div><span>Aposta</span><b>{b.aposta != null ? num(b.aposta, 2) : "–"}</b></div>
        <div><span>Volta se bater</span>
          <b>{paga && b.aposta != null ? num(b.aposta * paga, 2) : "–"}</b></div>
        <div className={`bt-situacao ${classe}`}>
          <span>{situacao}</span>
          <b>{movimentoNaTela(b, provisorio, paga)}</b>
        </div>
      </footer>
    </article>
  );
}
