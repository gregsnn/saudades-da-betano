// Os estados do passo e da barra da contagem, lado a lado.
import type { Meta, StoryObj } from "@storybook/react-vite";
import type { Passo } from "../api/tipos";
import { BarraDaLinha, LinhaDoPasso, Passos } from "./Passo";

const escanteios: Passo = {
  chave: "escanteios_casa_over_4_5",
  linha: "Criciúma: mais de 4.5",
  mercado: "Escanteios",
  familia: "escanteios",
  quem: "casa",
  alvo: 5,
  mais: true,
  conta: "escanteios",
};
const cartoes: Passo = {
  chave: "cartoes_under_4_5",
  linha: "Menos de 4.5",
  mercado: "Cartões amarelos",
  familia: "cartoes",
  quem: "total",
  alvo: 5,
  mais: false,
  conta: "amarelos",
};

const meta: Meta<typeof LinhaDoPasso> = {
  title: "ui/Passo",
  component: LinhaDoPasso,
};
export default meta;

export const TodosOsEstados: StoryObj = {
  render: () => (
    <Passos>
      <LinhaDoPasso estado="esperando" linha="Mais de 2.5" mercado="Total de gols" />
      <LinhaDoPasso estado="faltando" linha="Ambas marcam: sim" mercado="Ambas marcam" />
      <LinhaDoPasso estado="batendo" linha="Criciúma" mercado="Resultado final" />
      <LinhaDoPasso estado="bateu" linha="Mais de 1.5" mercado="Total de gols" />
      <LinhaDoPasso estado="caiu" linha="Menos de 2.5" mercado="Total de gols" />
      <LinhaDoPasso estado="anulada" linha="Avaí ou empate" mercado="Chance dupla" />
    </Passos>
  ),
};

export const ComAContagemAoVivo: StoryObj = {
  render: () => (
    <Passos>
      <LinhaDoPasso estado="faltando" linha={escanteios.linha} mercado={escanteios.mercado}>
        <BarraDaLinha p={escanteios} n={3} />
      </LinhaDoPasso>
      <LinhaDoPasso estado="bateu" linha={escanteios.linha} mercado={escanteios.mercado}>
        <BarraDaLinha p={escanteios} n={6} />
      </LinhaDoPasso>
      <LinhaDoPasso estado="batendo" linha={cartoes.linha} mercado={cartoes.mercado}>
        <BarraDaLinha p={cartoes} n={2} />
      </LinhaDoPasso>
      <LinhaDoPasso estado="caiu" linha={cartoes.linha} mercado={cartoes.mercado}>
        <BarraDaLinha p={cartoes} n={5} />
      </LinhaDoPasso>
    </Passos>
  ),
};
