// O card de bilhete com bilhetes de um dia de verdade (testes/amostras), em
// cada estado: bateu, caiu, em jogo, caiu pelo ao vivo, anulado (jogo
// cancelado) e a multipla com um jogo cancelado.
//
// Cada estado sai de um bilhete real da amostra, com a situacao ajustada:
// ate 30/09/2026 a historia "Bateu" procurava um bilhete que bateu, a
// amostra nao tinha nenhum, e ela mostrava em silencio um que caiu.
import type { Meta, StoryObj } from "@storybook/react-vite";
import type { Bilhete, Bilhetes } from "../../api/tipos";
import doArquivo from "../../testes/amostras/bilhetes.json";
import { CartaoDoBilhete } from "./CartaoDoBilhete";

const { bilhetes } = doArquivo as unknown as Bilhetes;

function daAmostra(achar: (b: Bilhete) => boolean, oQue: string): Bilhete {
  const achado = bilhetes.find(achar);
  if (!achado) throw new Error(`a amostra (testes/amostras/bilhetes.json) nao tem ${oQue}`);
  return achado;
}

const caiu = daAmostra(b => b.situacao === "nao_bateu", "bilhete que caiu");
const emJogo = daAmostra(b => b.situacao === "aguardando", "bilhete aguardando");
const multipla = daAmostra(
  b => b.situacao === "aguardando" && b.selecoes.length > 1,
  "multipla aguardando",
);

const CANCELADO = "Jogo cancelado: seleção anulada, fora da conta do bilhete.";

// O mesmo bilhete que caiu, como se tivesse batido: seleções batidas, sem o
// porque da falha, e o lucro na banca.
const bateu: Bilhete = {
  ...caiu,
  situacao: "bateu",
  falharam: 0,
  pontos: caiu.chance ? caiu.valor / caiu.chance : null,
  movimento: caiu.aposta != null && caiu.chance ? caiu.aposta / caiu.chance - caiu.aposta : null,
  selecoes: caiu.selecoes.map(s => ({
    ...s,
    situacao: "bateu",
    motivo: null,
    motivo_tipo: null,
  })),
};

// A simples de um jogo cancelado: nem bateu nem caiu, a aposta volta.
const anulado: Bilhete = {
  ...emJogo,
  selecoes: [{ ...emJogo.selecoes[0]!, situacao: "anulada", motivo: CANCELADO }],
  situacao: "anulado",
  chance: null,
  pontos: null,
  movimento: 0,
};

// A multipla com o primeiro jogo cancelado: ele sai da conta, e a chance e
// so a dos outros.
const [cancelada, ...outras] = multipla.selecoes;
const multiplaComCancelado: Bilhete = {
  ...multipla,
  selecoes: [{ ...cancelada!, situacao: "anulada", motivo: CANCELADO }, ...outras],
  chance: outras.reduce((chance, s) => chance * s.prob, 1),
};

const meta: Meta<typeof CartaoDoBilhete> = {
  title: "Bilhetes/Card do bilhete",
  component: CartaoDoBilhete,
  args: { jogos: new Map(), estados: {}, previstos: new Map() },
  decorators: [Historia => <div style={{ maxWidth: 420 }}>{Historia()}</div>],
};
export default meta;
type Historia = StoryObj<typeof CartaoDoBilhete>;

export const Bateu: Historia = { args: { b: bateu } };
export const NaoBateu: Historia = { args: { b: caiu } };
export const EmJogo: Historia = { args: { b: emJogo } };
export const CaiuPeloAoVivo: Historia = {
  args: {
    b: emJogo,
    estados: {
      [emJogo.id]: {
        resultado: "caiu",
        fase: "decidido",
        provisorio: "caiu",
        decidido_em: null,
        colocado: 1,
        voltou: 0,
      },
    },
  },
};
export const AnuladoPorJogoCancelado: Historia = { args: { b: anulado } };
export const MultiplaComUmJogoCancelado: Historia = { args: { b: multiplaComCancelado } };
// A versao da foto para compartilhar (FotoDoBilhete): sem aposta nem retorno.
export const FotoLimpa: Historia = { args: { b: emJogo, limpo: true } };
export const FotoLimpaQueBateu: Historia = { args: { b: bateu, limpo: true } };
