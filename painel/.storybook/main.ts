// O Storybook do painel (npm run storybook): as pecas visuais de ui/ e os
// cartoes, cada estado lado a lado, sem precisar do servidor nem de jogo
// rolando. Usa o mesmo vite.config.ts (os modulos de CSS).
import type { StorybookConfig } from "@storybook/react-vite";

const config: StorybookConfig = {
  framework: "@storybook/react-vite",
  stories: ["../src/**/*.stories.tsx"],
};

export default config;
