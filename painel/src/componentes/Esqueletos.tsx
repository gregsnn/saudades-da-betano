// Os esqueletos: enquanto os dados chegam, cada aba mostra o formato do que
// vem (a mesma casca dos cards de verdade - .card, .bt, .av-card, o mesmo
// Mosaico), em vez de um "Carregando..." solto. Quando os dados chegam, o
// conteudo entra no lugar sem a tela pular.

import type { CSSProperties } from "react";
import { Mosaico } from "./Mosaico";
import "./Esqueletos.css";

// Um pedaco cinza com o brilho passando (estilo.css, .osso).
export function Osso({
  l = "100%",
  a = 12,
  r,
  estilo,
}: {
  l?: number | string;
  a?: number | string;
  r?: number | string;
  estilo?: CSSProperties;
}) {
  return <span className="osso" style={{ width: l, height: a, borderRadius: r, ...estilo }} />;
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
    <div className={`lado ${visita ? "visita" : "dono"}`}>
      <Osso l="clamp(30px, 3.4vw, 42px)" a="clamp(30px, 3.4vw, 42px)" r="50%" />
      <div className="osso-pilha" style={{ alignItems: visita ? "flex-end" : "flex-start" }}>
        <Osso l={varia(i + (visita ? 2 : 0), 120)} a={16} estilo={{ maxWidth: 140 }} />
        <Osso l={70} a={10} />
        <Osso l={96} a={14} r={999} />
      </div>
    </div>
  );
}

export function EsqueletoDeJogos({ n = 6 }: { n?: number }) {
  return (
    <Esperando classe="grid">
      {Array.from({ length: n }, (_, i) => (
        <div key={i} className="card">
          <div className="card-osso">
            <div className="card-topo">
              <Osso l={88} a={12} />
              <Osso l={varia(i, 30)} a={12} estilo={{ maxWidth: 180 }} />
              <span className="direita">
                <Osso l={90} a={20} r={999} />
                <Osso l={110} a={20} r={999} />
              </span>
            </div>
            <div className="confronto">
              <LadoOsso i={i} />
              <div className="mega-bloco">
                <Osso l={84} a={44} r={10} />
                <Osso l={90} a={10} />
              </div>
              <LadoOsso visita i={i} />
            </div>
            <Osso a={8} r={999} estilo={{ marginTop: "var(--esp-4)" }} />
            <div className="osso-linha" style={{ marginTop: "var(--esp-3)" }}>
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
    <Esperando classe="corpo">
      <div className="painel osso-pilha">
        <Osso l="55%" a={13} />
        {Array.from({ length: 9 }, (_, i) => (
          <Osso key={i} l={varia(i, 100)} a={10} />
        ))}
      </div>
      <div className="painel osso-pilha">
        <Osso l="45%" a={13} />
        <Osso a={170} r={8} />
      </div>
      <div className="painel osso-pilha">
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
    <div className="bt">
      <div className="bt-topo">
        <Osso l={varia(i, 60)} a={15} />
        <Osso l={46} a={15} estilo={{ marginLeft: "auto" }} />
      </div>
      <div className="osso-pilha" style={{ padding: "12px 14px" }}>
        {Array.from({ length: jogos }, (_, k) => (
          <div key={k} className="osso-pilha">
            <div className="osso-linha">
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
      <div className="osso-faixa">
        {[0, 1, 2, 3].map(i => (
          <div key={i} className="osso-bloco">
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
    <div className="av-card osso-pilha">
      <div className="osso-linha">
        <Osso l={varia(i, 50)} a={11} />
        <Osso l={40} a={11} estilo={{ marginLeft: "auto" }} />
      </div>
      <div className="osso-linha" style={{ justifyContent: "space-between" }}>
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
    <Esperando classe="osso-pilha osso-tabelas">
      {Array.from({ length: blocos }, (_, b) => (
        <div key={b} className="osso-tabela osso-pilha">
          <Osso l={varia(b, 35)} a={16} />
          {Array.from({ length: linhas }, (_, i) => (
            <div key={i} className="osso-linha">
              <Osso l={varia(i + b, 40)} a={11} />
              <Osso l={48} a={11} estilo={{ marginLeft: "auto" }} />
              <Osso l={48} a={11} />
            </div>
          ))}
        </div>
      ))}
    </Esperando>
  );
}
