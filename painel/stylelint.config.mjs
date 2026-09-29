// As regras do CSS (npm run lint). Alem do padrao do Stylelint, tres
// combinados do painel:
//   * cor so em tokens.css - o resto usa var(--...);
//   * nada de !important: a ordem das camadas (@layer) decide;
//   * classes em minusculas, com hifen ou sublinhado (nao_bateu vem do
//     estado que o servidor manda).
export default {
  extends: ["stylelint-config-standard"],
  rules: {
    "color-no-hex": true,
    "color-named": "never",
    "declaration-no-important": true,
    "selector-max-id": 0,
    "selector-class-pattern": [
      "^[a-z][a-z0-9]*(?:[-_][a-z0-9]+)*$",
      { message: "classe em minusculas, com - ou _ (ex.: bt-passo, nao_bateu)" },
    ],
    // Com um modulo por componente e as camadas, dois seletores so competem
    // dentro do mesmo bloco; a regra acusava ".leitura b" contra
    // ".faixa-legenda .l-casa b", que nunca pegam o mesmo elemento.
    "no-descending-specificity": null,
    // O formato (linhas em branco, uma declaracao por linha) e do Biome
    // (npm run formatar); aqui so o que e regra.
    "declaration-block-single-line-max-declarations": null,
    "rule-empty-line-before": null,
    "comment-empty-line-before": null,
    // Os modulos exportam as classes para o React: :global/:local e composes.
    "selector-pseudo-class-no-unknown": [true, { ignorePseudoClasses: ["global", "local"] }],
  },
  overrides: [
    {
      files: ["src/estilos/tokens.css"],
      rules: { "color-no-hex": null },
    },
  ],
};
