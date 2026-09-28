// Aba Jogos: os proximos jogos, um card por jogo.

import { useDeferredValue, useEffect, useMemo, useState } from "react";
import { useJogoInteiro, useJogos } from "../api/consultas";
import type { Extra, Jogo, JogoDaForma, JogoDaLista, Sequencia } from "../api/tipos";
import { useAosPoucos } from "../componentes/AosPoucos";
import { Barreira } from "../componentes/Barreira";
import { Elenco } from "../componentes/Elenco";
import { EsqueletoDeJogos, EsqueletoDoCorpo } from "../componentes/Esqueletos";
import { Busca, Carregando, Escolha, Escudo } from "../componentes/basicos";
import {
  casaComBusca, ChipsDia, doCampeonato, opcoesDeDia, opcoesDeLiga, passaNoDia,
} from "../componentes/filtros";
import { irPara } from "../navegacao";
import { distTotal, matrizPlacares, pct, quando, sinal } from "../util/numeros";

const ORDENS: Record<string, (j: JogoDaLista) => number | string> = {
  // Confianca baixa desce na lista: o desvio existe, mas apoiado em pouco.
  leitura: j => -Math.abs(j.highlight?.delta ?? 0) * (j.confidence === "baixa" ? 0.5 : 1),
  data: j => j.utc_date,
  gols: j => -j.expected_total,
  over: j => -j.over_2_5,
  btts: j => -j.btts,
  under: j => -j.under_2_5,
};

const OPCOES_DE_ORDEM = [
  ["leitura", "Jogos que mais fogem do normal primeiro"],
  ["data", "Por horário do jogo"],
  ["gols", "Mais gols esperados primeiro"],
  ["over", "Maior chance de sair 3 gols ou mais"],
  ["btts", "Maior chance de os dois times marcarem"],
  ["under", "Maior chance de sair no máximo 2 gols"],
] as const;

// ====================================================================
// Pecas do card
// ====================================================================

function Delta({ delta }: { delta?: number | null }) {
  if (delta === null || delta === undefined) return <div className="delta" />;
  const pontos = Math.round(delta * 100);
  if (Math.abs(pontos) < 3) return <div className="delta zero">=</div>;
  return <div className={`delta ${pontos > 0 ? "up" : "down"}`}>{sinal(pontos)}</div>;
}

// Barras finas: azul quando e sobre o mandante, laranja sobre o visitante,
// neutra quando e sobre o jogo inteiro.
function Barra({ rotulo, valor, cor, delta }: {
  rotulo: string; valor: number; cor?: string; delta?: number | null;
}) {
  return (
    <div className="linha-barra">
      <label>{rotulo}</label>
      <div className="valor">{pct(valor)}</div>
      <Delta delta={delta} />
      <div className="trilho">
        <div className="preenche"
          style={{ width: `${(valor * 100).toFixed(1)}%`, background: cor ?? "var(--ink-3)" }} />
      </div>
    </div>
  );
}

// Quem ganha, como escala divergente: mandante de um lado, visitante do
// outro, empate no cinza do meio.
function FaixaResultado({ j }: { j: JogoDaLista }) {
  return (
    <div className="quemganha">
      <div className="faixa">
        <i style={{ width: `${j.home_win * 100}%`, background: "var(--casa)" }} />
        <i style={{ width: `${j.draw * 100}%`, background: "var(--neutro)" }} />
        <i style={{ width: `${j.away_win * 100}%`, background: "var(--fora)" }} />
      </div>
      <div className="faixa-legenda">
        <span className="l-casa"><b>{pct(j.home_win)}</b> {j.home_short}</span>
        <span>empate <b>{pct(j.draw)}</b></span>
        <span className="l-fora">{j.away_short} <b>{pct(j.away_win)}</b></span>
      </div>
    </div>
  );
}

// 36 celulas num tom so, claro para escuro; o placar mais provavel ganha
// contorno.
function MatrizPlacar({ j }: { j: Jogo }) {
  const teto = 5;
  const grade = matrizPlacares(j.lambda_home, j.lambda_away, teto);
  const maior = Math.max(...grade.flat());
  const eixo = Array.from({ length: teto + 1 }, (_, i) => i);
  return (
    <>
      <div className="painel-titulo">Placar mais provável
        <i>quanto mais claro, mais provável — passe o mouse para o número</i></div>
      <div className="matriz">
        <div className="eixo" />
        {eixo.map(f => <div key={`f${f}`} className="eixo">{f}</div>)}
        {eixo.map(c => [
          <div key={`c${c}`} className="eixo">{c}</div>,
          ...eixo.map(f => {
            const p = grade[c]![f]!;
            // A raiz da razao: sem ela so a celula do topo aparece.
            const forca = Math.sqrt(p / maior);
            return (
              <div key={`${c}-${f}`} className={`celula${p === maior ? " top" : ""}`}
                title={`${c}-${f}: ${(p * 100).toFixed(1)}%`}
                style={{
                  background: `rgba(74,149,238,${(forca * 0.92).toFixed(3)})`,
                  color: forca > 0.55 ? "#fff" : "var(--ink-3)",
                }}>
                {p >= 0.04 ? Math.round(p * 100) : ""}
              </div>
            );
          }),
        ])}
      </div>
      <div className="matriz-eixos">
        <span><b style={{ color: "var(--casa)" }}>↓</b> gols do {j.home_short}</span>
        <span>gols do {j.away_short} <b style={{ color: "var(--fora)" }}>→</b></span>
      </div>
    </>
  );
}

// Quantos gols saem: responde de um olhar se o jogo e travado ou aberto.
function DistribuicaoGols({ j }: { j: Jogo }) {
  const d = distTotal(j.lambda_home, j.lambda_away);
  const maior = Math.max(...d);
  const rotulos = ["0", "1", "2", "3", "4", "5+"];
  return (
    <>
      <div className="painel-titulo">Quantos gols saem
        <i>a chance de cada total, do 0 ao 5 ou mais</i></div>
      <div className="dist">
        {d.map((p, i) => (
          <div key={i} className={`dist-col${p === maior ? " pico" : ""}`}>
            <span>{Math.round(p * 100)}</span>
            <div className="dist-barra" style={{ height: `${(p / maior * 100).toFixed(1)}%` }}
              title={`${rotulos[i]} gols: ${(p * 100).toFixed(1)}%`} />
          </div>
        ))}
      </div>
      <div className="dist-eixo">{rotulos.map(r => <span key={r}>{r}</span>)}</div>
    </>
  );
}

function Leitura({ j }: { j: Jogo }) {
  const h = j.highlight;
  if (!h || h.base === null || h.base === undefined) return null;
  const pontos = Math.round((h.delta ?? 0) * 100);
  if (Math.abs(pontos) < 3) {
    return (
      <div className="leitura">Nada neste jogo foge do que costuma acontecer no
        campeonato. <b>Pelos números, é uma partida comum.</b></div>
    );
  }
  const iv = j.intervals?.[h.chave];
  const faixa = iv ? ` (faixa ${Math.round(iv.lo * 100)}–${Math.round(iv.hi * 100)}%)` : "";
  return (
    <div className="leitura">
      O que mais chama atenção: <b>{h.market}</b> tem <b>{pct(h.prob)}</b> de
      chance{faixa}. No {j.league_nome} isso acontece em {pct(h.base)} dos jogos
      — {Math.abs(pontos)} pontos {pontos > 0 ? "acima" : "abaixo"} do normal.
    </div>
  );
}

function ResumoDestaque({ j }: { j: JogoDaLista }) {
  const h = j.highlight;
  if (!h || h.delta === null || h.delta === undefined) return null;
  const pontos = Math.round(h.delta * 100);
  if (Math.abs(pontos) < 3) return <span>nada foge do normal</span>;
  return (
    <span><b>{h.market}</b>{" "}
      <span className="junto">{pct(h.prob)}{" "}
        <i className={`delta ${pontos > 0 ? "up" : "down"}`}
          style={{ display: "inline", fontStyle: "normal" }}>{sinal(pontos)}</i></span>
    </span>
  );
}

function ParteExtra({ j, dados, titulo }: { j: Jogo; dados?: Extra | null; titulo: string }) {
  if (!dados) return null;
  const a = dados.arbitro;
  return (
    <div className="extra">
      <div className="extra-topo"><b>{dados.total.toFixed(1)}</b> {titulo}{" "}
        <i>{dados.casa.toFixed(1)} do {j.home_short} · {dados.fora.toFixed(1)} do {j.away_short}</i>
        {a && <>{" "}<i>com {a.nome} ({a.jogos} jogos): {a.fator >= 1 ? "+" : ""}{Math.round((a.fator - 1) * 100)}%</i></>}
      </div>
      <div className="extra-linhas">
        {Object.entries(dados.linhas).map(([n, p]) => (
          <span key={n}><i>+{n.replace(".", ",")}</i> {pct(p)}</span>
        ))}
      </div>
    </div>
  );
}

function Extras({ j }: { j: Jogo }) {
  if (!j.extras) return null;
  return (
    <>
      <div className="painel-titulo">Escanteios e cartões
        <i>estimativa mais fraca que a de gols — leia como ordem de grandeza</i></div>
      <div className="extras">
        <ParteExtra j={j} dados={j.extras.escanteios} titulo="escanteios" />
        <ParteExtra j={j} dados={j.extras.cartoes} titulo="cartões amarelos" />
      </div>
    </>
  );
}

// O valor no JSON vem sem acento ("media"); na tela, com.
const NOME_DA_CONFIANCA = { alta: "alta", media: "média", baixa: "baixa" } as const;

const CLASSE_DA_FORMA = { V: "bom", E: "alerta", D: "ruim" } as const;
const NOME_DA_FORMA = { V: "Vitória", E: "Empate", D: "Derrota" } as const;

function Forma({ jogos }: { jogos?: JogoDaForma[] | null }) {
  if (!jogos?.length) return null;
  return (
    <span className="forma">
      {jogos.map((jogo, i) => {
        // Sem a colocacao do adversario, "venceu" nao diz se foi contra o lider.
        const colocacao = jogo.colocacao_adversario ? ` (${jogo.colocacao_adversario}º colocado)` : "";
        const titulo = `${NOME_DA_FORMA[jogo.resultado]} ${jogo.gols_time}-${jogo.gols_adversario}`
          + ` vs ${jogo.adversario}${colocacao} · ${jogo.mando === "casa" ? "em casa" : "fora"}`;
        return (
          <i key={i} className={`forma-ponto ${CLASSE_DA_FORMA[jogo.resultado] ?? ""}`} title={titulo}>
            {jogo.resultado}
          </i>
        );
      })}
    </span>
  );
}

function ResumoDeForma({ sequencia, saldo }: { sequencia?: Sequencia | null; saldo?: number | null }) {
  if (!sequencia || saldo === undefined || saldo === null) return null;
  const jogos = sequencia.contagem === 1 ? "jogo" : "jogos";
  const texto = sequencia.tipo === "invicto"
    ? `Invicto há ${sequencia.contagem} ${jogos}`
    : `${sequencia.contagem} ${jogos} sem vencer`;
  return <span className="resumo-forma">{texto} · saldo {sinal(saldo)}</span>;
}

function Lado({ j, lado }: { j: JogoDaLista; lado: "home" | "away" }) {
  const casa = lado === "home";
  const colocacao = casa ? j.home_colocacao : j.away_colocacao;
  return (
    <div className={`lado ${casa ? "dono" : "visita"}`}>
      <Escudo url={casa ? j.home_crest : j.away_crest} />
      <div>
        <div className="nome-time">{casa ? j.home_short : j.away_short}</div>
        <span className="mando">
          {!casa && colocacao ? <span className="colocacao">{colocacao}º · </span> : null}
          {casa ? "em casa" : "visitante"}
          {casa && colocacao ? <span className="colocacao"> · {colocacao}º</span> : null}
        </span>
        <Forma jogos={casa ? j.home_forma : j.away_forma} />
        <ResumoDeForma sequencia={casa ? j.home_sequencia : j.away_sequencia}
          saldo={casa ? j.home_saldo_recente : j.away_saldo_recente} />
      </div>
    </div>
  );
}

// O corpo so e montado quando o card abre: com centenas de jogos, montar a
// matriz de cada um travaria a primeira pintura. E o jogo inteiro so vem
// entao (a lista traz o que o card fechado mostra): o esqueleto segura o
// lugar enquanto ele chega.
function CorpoDoJogo({ id }: { id: number }) {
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

function Card({ j }: { j: JogoDaLista }) {
  const [aberto, setAberto] = useState(false);
  return (
    <details className="card" onToggle={e => setAberto(e.currentTarget.open)}>
      <summary>
        <div className="card-topo">
          <span className="quando">{quando(j.utc_date)}</span>
          <span className="liga">{j.league_nome}</span>
          <span className="direita">
            <span className={`selo ${j.tag}`}>{j.tag_label}</span>
            <span className={`selo ${j.confidence}`}>Confiança {NOME_DA_CONFIANCA[j.confidence]}</span>
          </span>
        </div>
        <div className="confronto">
          <Lado j={j} lado="home" />
          <div className="mega-bloco">
            <div className="mega">{j.expected_total.toFixed(2)}</div>
            <span className="mega-rotulo">gols esperados</span>
          </div>
          <Lado j={j} lado="away" />
        </div>
        <FaixaResultado j={j} />
        <div className="destaque">
          <ResumoDestaque j={j} />
          <span className="abrir">ver o jogo inteiro ›</span>
        </div>
      </summary>
      {aberto && <CorpoDoJogo id={j.fixture_id} />}
    </details>
  );
}

// ====================================================================
// A aba
// ====================================================================

export function TelaJogos({ campeonato }: { campeonato: string | null }) {
  const { data: jogos, error } = useJogos();
  const [dia, setDia] = useState<string | null>(null);
  const [ordem, setOrdem] = useState<string>("leitura");
  const [busca, setBusca] = useState("");
  // A lista segue a busca um instante depois: a letra aparece no campo na
  // hora, e o filtro dos jogos roda sem segurar a digitacao.
  const buscaDaLista = useDeferredValue(busca);

  // O campeonato vem do endereco (menu lateral). Os dias sao os dele: um
  // campeonato que so joga daqui a cinco dias abre no dia em que joga.
  const doEscolhido = useMemo(
    () => (jogos ?? []).filter(j => doCampeonato(j, campeonato)), [jogos, campeonato],
  );
  useEffect(() => { setDia(null); }, [campeonato]);
  const dias = useMemo(() => opcoesDeDia(doEscolhido), [doEscolhido]);
  const ligas = useMemo(() => (jogos ? opcoesDeLiga(jogos) : []), [jogos]);
  const diaAtivo = dia ?? dias[0]?.[0] ?? "todos";

  const lista = useMemo(() => {
    const chave = ORDENS[ordem]!;
    return doEscolhido
      .filter(j => passaNoDia(j, diaAtivo) && casaComBusca(j, buscaDaLista))
      .sort((a, b) => (chave(a) > chave(b) ? 1 : -1));
  }, [doEscolhido, diaAtivo, buscaDaLista, ordem]);

  const { visiveis, fimDaLista } = useAosPoucos(
    lista, `${campeonato}|${diaAtivo}|${buscaDaLista}|${ordem}`);

  if (!jogos) return <Carregando erro={error} esqueleto={<EsqueletoDeJogos />} />;

  return (
    <section>
      <div className="controls">
        <ChipsDia opcoes={dias} atual={diaAtivo} aoTrocar={setDia} />
        <div className="barra-filtros">
          <Busca valor={busca} aoTrocar={setBusca} />
          <Escolha valor={campeonato ?? "todas"} opcoes={ligas}
            aoTrocar={v => irPara("jogos", v === "todas" ? null : v)} />
          <Escolha valor={ordem} opcoes={OPCOES_DE_ORDEM} aoTrocar={setOrdem} />
        </div>
      </div>
      {lista.length
        ? <>
            <div className="grid">{visiveis.map(j => (
              <Barreira key={j.fixture_id} tamanho="card" onde="card de jogo"><Card j={j} /></Barreira>
            ))}</div>
            {fimDaLista}
          </>
        : <div className="empty">{jogos.length
            ? "Nenhum jogo nesse dia. Tente outro filtro."
            : "Nenhum jogo marcado para os próximos dias."}</div>}
    </section>
  );
}
