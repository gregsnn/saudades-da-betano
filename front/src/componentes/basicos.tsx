// Pecas pequenas que mais de uma aba usa.

import type { ReactNode } from "react";
import css from "../ui/basicos.module.css";
import controlesCss from "../ui/controles.module.css";

export function Escudo({ url, pequeno }: { url?: string | null; pequeno?: boolean }) {
  const classe = pequeno ? css.escudoPequeno : css.escudo;
  if (!url) return <div className={classe} />;
  return (
    <img
      className={classe}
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
// erro, o que fazer, com o motivo tecnico embaixo.
export function Carregando({ erro, esqueleto }: { erro?: Error | null; esqueleto?: ReactNode }) {
  if (erro)
    return (
      <div className={css.empty}>
        <p>Não deu para carregar os dados. O painel do PC está aberto?</p>
        <button type="button" className={controlesCss.chip} onClick={() => location.reload()}>
          Tentar de novo
        </button>
        <p>{erro.message}</p>
      </div>
    );
  return esqueleto ?? <div className={css.empty}>Carregando…</div>;
}

function Aviso({ children }: { children: ReactNode }) {
  return <div className={css.aviso}>{children}</div>;
}

// A explicacao de uma aba, recolhida num botao ("Como ler esta aba"): quem ja
// sabe nao precisa ve-la toda vez.
export function ComoLer({ children }: { children: ReactNode }) {
  return (
    <details className={css.comoLer}>
      <summary>Como ler esta aba</summary>
      <Aviso>{children}</Aviso>
    </details>
  );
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
  // O nome da escolha para quem usa leitor de tela ("Dia", "Nível"...):
  // obrigatorio - lista sem nome o leitor le so "caixa de selecao".
  rotulo: string;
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
  dica = "Buscar time…",
}: {
  valor: string;
  aoTrocar: (v: string) => void;
  dica?: string;
}) {
  return (
    <input
      className={controlesCss.busca}
      type="search"
      placeholder={dica}
      aria-label={dica}
      value={valor}
      onChange={e => aoTrocar(e.currentTarget.value)}
    />
  );
}

// Uma tabela simples: cabecalho e linhas de texto.
export function Tabela({ cabecalho, linhas }: { cabecalho: string[]; linhas: ReactNode[][] }) {
  return (
    <div
      className={css.tabelaRolavel}
      // biome-ignore lint/a11y/noNoninteractiveTabindex: regiao rolavel, o teclado precisa chegar nela
      tabIndex={0}
    >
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
