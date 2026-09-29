// O card de bilhete com bilhetes de um dia de verdade (testes/amostras):
// bateu, caiu, rolando, e o mesmo bilhete com o ao vivo por cima.
import type { Meta, StoryObj } from "@storybook/react-vite";
import type { Bilhetes } from "../../api/tipos";
import doArquivo from "../../testes/amostras/bilhetes.json";
import { CartaoDoBilhete } from "./CartaoDoBilhete";

const { bilhetes } = doArquivo as unknown as Bilhetes;
const primeiroCom = (situacao: string) =>
  bilhetes.find(b => b.situacao === situacao) ?? bilhetes[0]!;

const meta: Meta<typeof CartaoDoBilhete> = {
  title: "Bilhetes/Card do bilhete",
  component: CartaoDoBilhete,
  args: { jogos: new Map(), estados: {}, previstos: new Map() },
  decorators: [Historia => <div style={{ maxWidth: 420 }}>{Historia()}</div>],
};
export default meta;
type Historia = StoryObj<typeof CartaoDoBilhete>;

export const Bateu: Historia = { args: { b: primeiroCom("bateu") } };
export const NaoBateu: Historia = { args: { b: primeiroCom("nao_bateu") } };
export const Aguardando: Historia = { args: { b: primeiroCom("aguardando") } };
export const CaiuPeloAoVivo: Historia = {
  args: {
    b: primeiroCom("aguardando"),
    estados: {
      [primeiroCom("aguardando").id]: {
        resultado: "caiu",
        fase: "decidido",
        provisorio: "caiu",
        decidido_em: null,
      },
    },
  },
};
