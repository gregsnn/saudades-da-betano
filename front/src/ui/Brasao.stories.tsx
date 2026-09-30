// O escudo (com a imagem, e a inicial quando ela falha) e o relogio do jogo.
import type { Meta, StoryObj } from "@storybook/react-vite";
import type { JogoAoVivo } from "../api/tipos";
import { Brasao, Relogio } from "./Brasao";

const jogo = (fase: JogoAoVivo["fase"], minuto = "") =>
  ({ fase, minuto, placar: [1, 0] }) as unknown as JogoAoVivo;

const meta: Meta<typeof Brasao> = { title: "ui/Brasão e relógio", component: Brasao };
export default meta;

export const Escudos: StoryObj = {
  render: () => (
    <div style={{ display: "flex", gap: 12 }}>
      <Brasao
        url="https://images.fotmob.com/image_resources/logo/teamlogo/8455_small.png"
        nome="Chelsea"
      />
      <Brasao url={null} nome="Avaí" />
      <Brasao url="https://endereco.invalido/escudo.png" nome="Criciúma" />
    </div>
  ),
};

export const Relogios: StoryObj = {
  render: () => (
    <div style={{ display: "grid", gap: 8 }}>
      <Relogio inicio="2026-09-29T22:00:00Z" />
      <Relogio jogo={jogo("1t", "23'")} inicio="2026-09-29T22:00:00Z" />
      <Relogio jogo={jogo("intervalo")} inicio="2026-09-29T22:00:00Z" />
      <Relogio jogo={jogo("fim")} inicio="2026-09-29T22:00:00Z" />
      <Relogio inicio="2026-09-28T22:00:00Z" encerrado />
    </div>
  ),
};
