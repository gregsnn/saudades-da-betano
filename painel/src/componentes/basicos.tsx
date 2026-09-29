// Pecas pequenas que mais de uma aba usa.

import type { ReactNode } from "react";

export function Escudo({ url }: { url?: string | null }) {
  if (!url) return <div className="escudo" />;
  return (
    <img
      className="escudo"
      src={url}
      alt=""
      loading="lazy"
      onError={e => {
        e.currentTarget.style.visibility = "hidden";
      }}
    />
  );
}

// Enquanto carrega, o esqueleto da aba (componentes/Esqueletos.tsx); se deu
// erro, o motivo.
export function Carregando({ erro, esqueleto }: { erro?: Error | null; esqueleto?: ReactNode }) {
  if (erro) return <div className="empty">Não deu para carregar os dados: {erro.message}</div>;
  return esqueleto ?? <div className="empty">Carregando…</div>;
}

export function Aviso({ children }: { children: ReactNode }) {
  return <div className="aviso">{children}</div>;
}

// Uma lista de escolha: [[valor, rotulo], ...].
export function Escolha({
  valor,
  opcoes,
  aoTrocar,
  rotulo,
}: {
  valor: string;
  opcoes: readonly (readonly [string, string])[];
  aoTrocar: (v: string) => void;
  // O nome da escolha para quem usa leitor de tela ("Dia", "Nível"...).
  rotulo?: string;
}) {
  return (
    <select value={valor} aria-label={rotulo} onChange={e => aoTrocar(e.currentTarget.value)}>
      {opcoes.map(([v, r]) => (
        <option key={v} value={v}>
          {r}
        </option>
      ))}
    </select>
  );
}

export function Busca({
  valor,
  aoTrocar,
  dica = "Buscar time...",
}: {
  valor: string;
  aoTrocar: (v: string) => void;
  dica?: string;
}) {
  return (
    <input
      className="busca"
      type="search"
      placeholder={dica}
      value={valor}
      onChange={e => aoTrocar(e.currentTarget.value)}
    />
  );
}

// Uma tabela simples: cabecalho e linhas de texto.
export function Tabela({ cabecalho, linhas }: { cabecalho: string[]; linhas: ReactNode[][] }) {
  return (
    <div className="tabela-rolavel">
      <table>
        <thead>
          <tr>
            {cabecalho.map((c, i) => (
              <th key={i}>{c}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {linhas.map((l, i) => (
            <tr key={i}>
              {l.map((c, j) => (
                <td key={j}>{c}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
