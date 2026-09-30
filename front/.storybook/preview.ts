// O CSS global da tela (tokens e base) em toda historia, no fundo escuro.
import type { Preview } from "@storybook/react-vite";
import "../src/estilos/tokens.css";
import "../src/estilos/base.css";

const preview: Preview = {
  parameters: { layout: "padded" },
};

export default preview;
