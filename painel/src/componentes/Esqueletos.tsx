// Os esqueletos: enquanto os dados chegam, cada aba mostra o formato do que
// vem (a mesma casca dos cards de verdade - .card, .bt, .av-card, o mesmo
// Mosaico), em vez de um "Carregando..." solto. Quando os dados chegam, o
// conteudo entra no lugar sem a tela pular.

import type { CSSProperties } from "react";
import cartaoCss from "../ui/cartao.module.css";
import { cx } from "../ui/cx";
import painelCss from "../ui/painel.module.css";
import css from "./Esqueletos.module.css";
import jogoCss from "./jogo/Jogo.module.css";
import { Mosaico } from "./Mosaico";

// Um pedaco cinza com o brilho passando (estilo.css, .osso).
// Um osso: largura, altura e raio (numero em px, ou qualquer medida CSS),
// que vao ao CSS como variaveis; `max` (px) prende a largura; `classe`,
// o que mais ele precisa (afastado, empurrado para a direita).
export function Osso({
  l = "100%",
  a = 12,
  r,
  max,
  classe,
}: {
  l?: number | string;
  a?: number | string;
  r?: number | string;
  max?: number;
  classe?: string;
}) {
  const px = (v?: number | string) => (typeof v === "number" ? `${v}px` : v);
  const medidas = { "--l": px(l), "--a": px(a), "--r": px(r), "--max": px(max) } as CSSProperties;
  return <span className={cx(css.osso, classe)} style={medidas} />;
}

function Esperando({ children, classe }: { children: React.ReactNode; classe?: string }) {
  return (
    <div className={classe} role="status" aria-busy="true" aria-label="Carregando">
      {children}
    </div>
  );
}

// Larguras que variam de um card para o outro: todos iguais parecem papel
// de parede, e nao conteudo chegando.
const VARIA = [0.72, 0.9, 0.62, 0.84, 0.7, 0.95];
const varia = (i: number, base: number) => `${Math.round(base * VARIA[i % VARIA.length]!)}%`;

// ------------------------------------------------------------ aba Jogos

function LadoOsso({ visita, i }: { visita?: boolean; i: number }) {
  return (
    <div className={cx(jogoCss.lado, css.lado, visita ? jogoCss.visita : jogoCss.dono)}>
      <Osso l="clamp(30px, 3.4vw, 42px)" a="clamp(30px, 3.4vw, 42px)" r="50%" />
      <div className={cx(css.ossoPilha, visita ? css.aDireita : css.aEsquerda)}>
        <Osso l={varia(i + (visita ? 2 : 0), 120)} a={16} max={140} />
        <Osso l={70} a={10} />
        <Osso l={96} a={14} r={999} />
      </div>
    </div>
  );
}

export function EsqueletoDeJogos({ n = 6 }: { n?: number }) {
  return (
    <Esperando classe={jogoCss.grid}>
      {Array.from({ length: n }, (_, i) => (
        <div key={i} className={jogoCss.card}>
          <div className={css.cardOsso}>
            <div className={jogoCss.cardTopo}>
              <Osso l={88} a={12} />
              <Osso l={varia(i, 30)} a={12} max={180} />
              <span className={jogoCss.direita}>
                <Osso l={90} a={20} r={999} />
                <Osso l={110} a={20} r={999} />
              </span>
            </div>
            <div className={jogoCss.confronto}>
              <LadoOsso i={i} />
              <div className={cx(jogoCss.megaBloco, css.megaBloco)}>
                <Osso l={84} a={44} r={10} />
                <Osso l={90} a={10} />
              </div>
              <LadoOsso visita i={i} />
            </div>
            <Osso a={8} r={999} classe={css.ossoAfastado} />
            <div className={cx(css.ossoLinha, css.afastada)}>
              <Osso l={varia(i + 1, 45)} a={12} />
              <Osso l={110} a={12} />
            </div>
          </div>
        </div>
      ))}
    </Esperando>
  );
}

// O card aberto, enquanto o jogo inteiro chega: os tres paineis.
export function EsqueletoDoCorpo() {
  return (
    <Esperando classe={jogoCss.corpo}>
      <div className={cx(painelCss.painel, css.ossoPilha)}>
        <Osso l="55%" a={13} />
        {Array.from({ length: 9 }, (_, i) => (
          <Osso key={i} l={varia(i, 100)} a={10} />
        ))}
      </div>
      <div className={cx(painelCss.painel, css.ossoPilha)}>
        <Osso l="45%" a={13} />
        <Osso a={170} r={8} />
      </div>
      <div className={cx(painelCss.painel, css.ossoPilha)}>
        <Osso l="40%" a={13} />
        {Array.from({ length: 5 }, (_, i) => (
          <Osso key={i} l={varia(i + 2, 100)} a={10} />
        ))}
      </div>
    </Esperando>
  );
}

// ------------------------------------------------------ bilhetes e ao vivo

// A altura de cada esqueleto varia como a dos cards de verdade: o Mosaico
// arruma as colunas igual.
const PESOS = [3, 2, 4, 2, 3, 3];

function BilheteOsso({ i }: { i: number }) {
  const jogos = PESOS[i % PESOS.length]! - 1;
  return (
    <div className={cartaoCss.bt}>
      <div className={cartaoCss.btTopo}>
        <Osso l={varia(i, 60)} a={15} />
        <Osso l={46} a={15} classe={css.aDireitaDoResto} />
      </div>
      <div className={cx(css.ossoPilha, css.noCartao)}>
        {Array.from({ length: jogos }, (_, k) => (
          <div key={k} className={css.ossoPilha}>
            <div className={css.ossoLinha}>
              <Osso l={22} a={22} r="50%" />
              <Osso l={varia(i + k, 70)} a={13} />
            </div>
            <Osso l={varia(i + k + 1, 85)} a={10} />
          </div>
        ))}
        <Osso a={30} r={8} />
      </div>
    </div>
  );
}

export function EsqueletoDeBilhetes() {
  return (
    <Esperando>
      <div className={css.ossoFaixa}>
        {[0, 1, 2, 3].map(i => (
          <div key={i} className={css.ossoBloco}>
            <Osso l="50%" a={10} />
            <Osso l="70%" a={22} />
          </div>
        ))}
      </div>
      <Mosaico
        itens={[0, 1, 2, 3, 4, 5]}
        chave={i => i}
        peso={i => PESOS[i]!}
        render={i => <BilheteOsso i={i} />}
      />
    </Esperando>
  );
}

function AoVivoOsso({ i }: { i: number }) {
  return (
    <div className={cx(css.avCard, css.ossoPilha)}>
      <div className={css.ossoLinha}>
        <Osso l={varia(i, 50)} a={11} />
        <Osso l={40} a={11} classe={css.aDireitaDoResto} />
      </div>
      <div className={cx(css.ossoLinha, css.nasPontas)}>
        <Osso l={36} a={36} r="50%" />
        <Osso l={70} a={30} r={8} />
        <Osso l={36} a={36} r="50%" />
      </div>
      {Array.from({ length: PESOS[i % PESOS.length]! }, (_, k) => (
        <Osso key={k} l={varia(i + k, 100)} a={10} />
      ))}
    </div>
  );
}

export function EsqueletoAoVivo() {
  return (
    <Esperando>
      <Mosaico
        itens={[0, 1, 2, 3]}
        chave={i => i}
        peso={i => PESOS[i]!}
        render={i => <AoVivoOsso i={i} />}
      />
    </Esperando>
  );
}

// -------------------------------------------- resultados, revisao, desempenho

// Um titulo e linhas de tabela: a forma das tres abas de tabela.
export function EsqueletoDeTabela({
  blocos = 2,
  linhas = 6,
}: {
  blocos?: number;
  linhas?: number;
}) {
  return (
    <Esperando classe={cx(css.ossoPilha, css.ossoTabelas)}>
      {Array.from({ length: blocos }, (_, b) => (
        <div key={b} className={cx(css.ossoTabela, css.ossoPilha)}>
          <Osso l={varia(b, 35)} a={16} />
          {Array.from({ length: linhas }, (_, i) => (
            <div key={i} className={css.ossoLinha}>
              <Osso l={varia(i + b, 40)} a={11} />
              <Osso l={48} a={11} classe={css.aDireitaDoResto} />
              <Osso l={48} a={11} />
            </div>
          ))}
        </div>
      ))}
    </Esperando>
  );
}
