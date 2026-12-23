// Aba Desempenho: quanto o modelo acerta, medido contra o que aconteceu.

import type { ReactNode } from "react";
import { useDesempenho } from "../api/consultas";
import type { Desempenho, MercadoConferido } from "../api/tipos";
import { Carregando, ComoLer, Tabela } from "../componentes/basicos";
import { EsqueletoDeTabela } from "../componentes/Esqueletos";
import { GraficoDeCalibracao } from "../componentes/GraficoDeCalibracao";
import { cx } from "../ui/cx";
import { num, pct } from "../util/numeros";
import css from "./Desempenho.module.css";

const ganho = (v: number) => `${v > 0 ? "+" : ""}${num(v * 100, 1)}%`;
const talvez = (v: number | null | undefined, f: (x: number) => string) => (v == null ? "–" : f(v));

// Os numeros-chave que abrem a aba (o resumo, antes das tabelas): quantas
// previsoes ja foram conferidas, em quantos mercados o que o modelo previu
// bate com o que aconteceu, quantos pedem atencao e o ganho sobre o chute.
function NumerosChave({
  mercados,
  metricas,
}: {
  mercados: Desempenho["mercados"];
  metricas: Desempenho["metricas"];
}) {
  if (!mercados?.conferidos) return null;
  const medidos = mercados.mercados.filter(m => m.veredito !== "poucos jogos");
  if (!medidos.length) return null;
  const dentro = medidos.filter(m => m.veredito === "dentro do esperado").length;
  const fora = medidos.length - dentro;
  // O mercado mais conhecido (3 gols ou mais), ou o primeiro que houver.
  const referencia = metricas?.find(m => m.mercado === "Mais de 2.5 gols") ?? metricas?.[0];
  return (
    <div className={css.numerosChave}>
      <div className={css.chave}>
        <b>{mercados.conferidos.toLocaleString("pt-BR")}</b>
        <span>previsões conferidas contra o placar real</span>
      </div>
      <div className={css.chave}>
        <b>
          {dentro} de {medidos.length}
        </b>
        <span>mercados em que o previsto bate com o que aconteceu (a diferença é só sorteio)</span>
      </div>
      <div className={cx(css.chave, fora ? css.alerta : undefined)}>
        <b>{fora}</b>
        <span>
          {fora === 1 ? "mercado saiu" : "mercados saíram"} mais ou menos do que o modelo dizia
        </span>
      </div>
      {referencia && (
        <div className={css.chave}>
          <b>{ganho(referencia.ganho)}</b>
          <span>ganho sobre o chute da taxa histórica · {referencia.mercado}</span>
        </div>
      )}
    </div>
  );
}

// O que e conta de conferencia: continua na tela, mas fechado.
function Detalhes({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <details className={css.detalhes}>
      <summary>{titulo}</summary>
      {children}
    </details>
  );
}

type Metricas = NonNullable<Desempenho["metricas"]>;

function TabelaDeAcerto({ metricas }: { metricas: Metricas }) {
  return (
    <Tabela
      cabecalho={[
        "O que foi previsto",
        "Jogos",
        "Erro médio",
        "Erro com castigo",
        "Ganho sobre o chute",
      ]}
      linhas={metricas.map(m => [
        m.mercado,
        m.jogos,
        num(m.brier, 3),
        num(m.log_loss, 3),
        ganho(m.ganho),
      ])}
    />
  );
}

function Acerto({
  metricas,
  porOrigem,
}: {
  metricas: Desempenho["metricas"];
  porOrigem: Desempenho["metricas_por_origem"];
}) {
  if (!metricas?.length) {
    return (
      <div className={css.bloco}>
        <h2>O quanto estas contas acertam</h2>
        <p>
          Nenhum jogo previsto terminou ainda. Assim que a primeira rodada passar, esta tabela
          começa a comparar o que foi previsto com o que aconteceu.
        </p>
      </div>
    );
  }
  return (
    <div className={css.bloco}>
      <h2>O quanto estas contas acertam</h2>
      <p>
        As duas primeiras colunas medem o tamanho do erro — quanto menor, melhor — e a segunda
        castiga com força quem crava um número alto e erra. A coluna que importa é a última: ela
        compara estas contas com o chute preguiçoso de sempre responder a taxa histórica do mercado
        (a de todos os jogos encerrados que o painel conhece).{" "}
        <b>0% quer dizer que o modelo não acrescenta nada</b>; negativo quer dizer que atrapalha.
      </p>
      {porOrigem?.odds.length ? (
        <>
          <h3>Previsões pela média das odds</h3>
          <TabelaDeAcerto metricas={porOrigem.odds} />
          <h3>Previsões pelo nosso cálculo de gols</h3>
          <TabelaDeAcerto metricas={porOrigem.app} />
        </>
      ) : (
        <TabelaDeAcerto metricas={metricas} />
      )}
    </div>
  );
}

function Calibracao({ calibracao }: { calibracao: Desempenho["calibracao"] }) {
  if (!calibracao?.length) {
    return (
      <div className={css.cartao}>
        <h2>Quando o modelo diz 70%, acontece 70% das vezes?</h2>
        <p>Ainda não há jogo previsto que tenha terminado.</p>
      </div>
    );
  }
  return (
    <div className={cx(css.cartao, css.compacto)}>
      <h2>Quando o modelo diz 70%, acontece 70% das vezes?</h2>
      <p>
        Cada linha junta os jogos em que a previsão de <b>saírem 3 gols ou mais</b> caiu naquela
        faixa. Se as duas últimas colunas forem parecidas, o número é confiável; se forem distantes,
        ele está torto para mais ou para menos. Aqui entram as duas previsões juntas: a da média das
        odds e a do nosso cálculo.
      </p>
      <Tabela
        cabecalho={["Faixa de chance", "Jogos", "Previsto", "Aconteceu"]}
        linhas={calibracao.map(c => [c.faixa, c.jogos, pct(c.previsto), pct(c.observado)])}
      />
    </div>
  );
}

function TodosOsMercados({ acerto }: { acerto: Desempenho["mercados"] }) {
  if (!acerto) return null;
  if (!acerto.conferidos) {
    return (
      <div className={css.cartao}>
        <h2>Todos os mercados, em todas as faixas</h2>
        <p>
          Cada mercado de cada previsão fica guardado, com qualquer chance, e é conferido depois do
          jogo. {acerto.pendentes} esperando o apito final.
        </p>
      </div>
    );
  }
  const cabecalho = ["faixa", "conferidos", "previsto", "aconteceu", "veredito"];
  const linha = (rotulo: string, m: MercadoConferido) => [
    rotulo,
    m.jogos,
    pct(m.previsto),
    pct(m.aconteceu),
    m.veredito,
  ];
  return (
    <>
      <div className={cx(css.cartao, css.largo)}>
        <h2>Todos os mercados, em todas as faixas</h2>
        <p>
          Cada mercado de cada previsão, com qualquer chance, conferido depois do jogo.{" "}
          {acerto.conferidos} conferidos, {acerto.pendentes} esperando. "Dentro do esperado" é a
          diferença que o sorteio explica (menos de dois desvios); com menos de 30 conferidos,
          nenhum veredito.
        </p>
        <div className={css.par}>
          <GraficoDeCalibracao
            titulo="O que o modelo disse contra o que aconteceu"
            pontos={acerto.faixas.map(f => ({
              rotulo: f.faixa ?? "",
              previsto: f.previsto,
              aconteceu: f.aconteceu,
              jogos: f.jogos,
              veredito: f.veredito,
            }))}
          />
          <Tabela cabecalho={cabecalho} linhas={acerto.faixas.map(f => linha(f.faixa ?? "", f))} />
        </div>
      </div>
      <details className={css.detalhes}>
        <summary>Por mercado: os {acerto.mercados.length} mercados, um a um</summary>
        <Tabela
          cabecalho={cabecalho}
          linhas={acerto.mercados.map(m => linha(m.rotulo ?? m.chave ?? "", m))}
        />
      </details>
    </>
  );
}

function Recalibracao({ r }: { r: Desempenho["recalibracao"] }) {
  if (!r?.medicao.length) return null;
  return (
    <div className={css.bloco}>
      <h2>Calibração, remedida sozinha</h2>
      <p>
        Quando o modelo diz 70%, acontece 70%? A inclinação responde: 1,00 é calibrado, abaixo disso
        o modelo está confiante demais, acima, tímido demais. Com 500 previsões conferidas ou mais e
        evidência forte, o ajuste do mercado é feito sozinho (o 1X2 só é avisado, nunca ajustado).
        Se um mercado promete sempre de menos, ou sempre demais, o nível dele também é corrigido.
      </p>
      <p>
        {r.novo ? (
          <>
            <b>Ajuste novo hoje</b> em {r.novo.mercados.join(", ")}: vale a partir da próxima
            atualização.
          </>
        ) : r.ajuste?.quando ? (
          `Último ajuste automático em ${r.ajuste.quando}.`
        ) : (
          "Nenhum ajuste automático até agora: os valores são os do backtest."
        )}
      </p>
      <Tabela
        cabecalho={["mercado", "jogos", "previsto", "aconteceu", "inclinação", "veredito"]}
        linhas={r.medicao.map(m => [
          m.mercado,
          m.jogos,
          talvez(m.previsto, pct),
          talvez(m.aconteceu, pct),
          talvez(m.inclinacao, v => num(v, 2)),
          m.veredito,
        ])}
      />
    </div>
  );
}

function DeOndeVem() {
  return (
    <div className={css.bloco}>
      <h2>De onde vêm esses números</h2>
      <p>
        Desde 23/12/2026, o jogo que tem odds usa a <b>média das odds das casas</b>, sem a margem
        delas: dela saem quantos gols cada lado deve fazer e a chance de cada placar. Medido em
        milhares de jogos, isso erra menos que o nosso cálculo.
      </p>
      <p>
        O jogo sem odds usa o nosso cálculo, que parte do que os dois times já fizeram: quantos gols
        o mandante costuma marcar jogando em casa, quantos o visitante costuma levar jogando fora, e
        assim por diante. Cruzando as duas coisas sai quantos gols cada lado deve fazer neste jogo.
        A partir daí, dá para calcular a chance de cada placar possível — e de tudo o mais: o total
        de gols, os dois times marcarem, quem ganha, o primeiro tempo.
      </p>
      <p>
        Jogos antigos contam, mas contam menos: um jogo de um ano atrás vale metade de um de hoje. E
        time com pouco histórico tem os números puxados para a média do campeonato, porque com
        quatro ou cinco jogos a diferença entre um time e outro ainda é quase sorteio. É isso que a
        etiqueta de confiança em cada jogo está dizendo.
      </p>
      <p>
        Seleções são diferentes: elas quase não se cruzam entre confederações, então a força delas
        vem do ranking Elo (eloratings.net), não dos gols.
      </p>
      <h2>E o árbitro?</h2>
      <p>
        Nos <b>gols</b>, ele não entra: descontada a liga, a variação de gols entre árbitros é{" "}
        <b>menor</b> que a de um sorteio aleatório.
      </p>
      <p>
        Nos <b>cartões</b>, entra. Quando a fonte já publicou quem apita, os cartões esperados são
        corrigidos pelo histórico do árbitro, encolhido como se ele tivesse mais 40 jogos na média.
        A melhora medida é pequena, mas acima do que o sorteio explica.
      </p>
      <p>
        O nosso cálculo descreve o que já aconteceu em campo. Nele não entra escalação, lesão,
        suspensão, importância do jogo nem troca de técnico.
      </p>
    </div>
  );
}

// O modelo contra o preco de fechamento (modelo/regua.py): a distancia para
// o melhor palpite publico que existe, nos mesmos jogos.
function Regua({ r }: { r: Desempenho["regua"] }) {
  const pontos = (v: number) => `${v > 0 ? "+" : ""}${num(v * 100, 1)}%`;
  return (
    <div className={css.bloco}>
      <h2>Contra o mercado de fechamento</h2>
      <p>
        A odd de fechamento, tirada a margem da casa, é o melhor palpite público sobre a chance de
        cada resultado. Aqui ela serve de régua: quanto o modelo erra a mais que ela, nos mesmos
        jogos. <b>Não é para apostar</b>; é para saber o tamanho da distância e se ela cai quando o
        modelo melhora. Só as ligas com odd nas planilhas públicas (as europeias e o Brasileirão).
      </p>
      {r ? (
        <Tabela
          cabecalho={[
            "Mercado",
            "Jogos",
            "Erro do modelo",
            "Erro do fechamento",
            "Modelo erra a mais",
            "Intervalo de 90%",
          ]}
          linhas={r.linhas.map(l => [
            l.mercado,
            l.jogos,
            num(l.modelo, 3),
            num(l.fechamento, 3),
            pontos(l.diferenca),
            l.lo != null && l.hi != null ? `${pontos(l.lo)} a ${pontos(l.hi)}` : "poucos jogos",
          ])}
        />
      ) : (
        <p>Nenhuma previsão conferida casou com uma odd de fechamento ainda.</p>
      )}
    </div>
  );
}

export function TelaDesempenho() {
  const { data, error } = useDesempenho();
  if (!data) return <Carregando erro={error} esqueleto={<EsqueletoDeTabela blocos={3} />} />;
  return (
    <section className={css.tela}>
      <ComoLer>
        <b>O modelo pode ser bom e o painel, ruim — ou o contrário.</b> Aqui é onde as duas coisas
        são medidas separadamente, contra o que de fato aconteceu. Nenhum número aqui é opinião:
        cada linha é conferida sozinha, a cada rodada, contra o placar real.
      </ComoLer>
      <NumerosChave mercados={data.mercados} metricas={data.metricas} />
      <div className={css.grade}>
        <Calibracao calibracao={data.calibracao} />
        <TodosOsMercados acerto={data.mercados} />
      </div>
      <Detalhes titulo="Detalhes técnicos: erro do modelo, calibração e régua do mercado">
        <Acerto metricas={data.metricas} porOrigem={data.metricas_por_origem} />
        <Recalibracao r={data.recalibracao} />
        <Regua r={data.regua} />
      </Detalhes>
      <Detalhes titulo="Como funciona a conta">
        <DeOndeVem />
      </Detalhes>
    </section>
  );
}
