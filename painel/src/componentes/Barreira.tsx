// A barreira de erro: se um pedaco da tela quebra ao desenhar (um dado que
// veio num formato inesperado), so ele some - no lugar, um aviso com
// "tentar de novo" - e o resto do painel segue de pe. Sem ela, um card com
// problema deixava a tela inteira em branco ate recarregar (React desmonta
// tudo num erro de desenho).
//
// Uma em volta de cada aba (App.tsx) e uma em volta de cada card. `recomeco`:
// mudou (outra aba, outro campeonato), a barreira tenta desenhar de novo.

import { Component, type ErrorInfo, type ReactNode } from "react";
import { avisarErro } from "../api/telemetria";
import { cx } from "../ui/cx";
import css from "./Barreira.module.css";

type Props = {
  children: ReactNode;
  // "aba" ocupa a area da aba; "card", o lugar de um card.
  tamanho?: "aba" | "card";
  onde: string;
  recomeco?: unknown;
};

export class Barreira extends Component<Props, { erro: Error | null }> {
  state = { erro: null as Error | null };

  static getDerivedStateFromError(erro: Error) {
    return { erro };
  }

  componentDidCatch(erro: Error, info: ErrorInfo) {
    console.error(`[${this.props.onde}]`, erro, info.componentStack);
    avisarErro(this.props.onde, erro);
  }

  componentDidUpdate(anteriores: Props) {
    if (this.state.erro && anteriores.recomeco !== this.props.recomeco) {
      this.setState({ erro: null });
    }
  }

  render() {
    if (!this.state.erro) return this.props.children;
    const card = this.props.tamanho === "card";
    return (
      <div className={cx(css.barreira, card && css.barreiraCard)} role="alert">
        <b>
          {card ? "Não deu para mostrar este item." : "Esta parte do painel falhou ao desenhar."}
        </b>
        <span>O resto do painel segue funcionando.</span>
        <button type="button" onClick={() => this.setState({ erro: null })}>
          Tentar de novo
        </button>
      </div>
    );
  }
}
