// "Quando o modelo diz 70%, acontece 70%?" em uma figura: cada faixa de
// chance e um ponto - o que o modelo disse (horizontal) contra o que
// aconteceu (vertical). Na diagonal, calibrado; acima dela, o modelo foi
// timido (aconteceu mais do que disse); abaixo, confiante demais.
//
// Uma serie so: sem legenda, o titulo diz o que e. Faixa com menos de 30
// conferidos vai vazada - o ponto existe, mas ainda e sorteio - e isso esta
// escrito embaixo, nao so na forma. A tabela logo abaixo tem os mesmos
// numeros para quem prefere ler.

import { type CSSProperties, useState } from "react";
import { pct } from "../util/numeros";
import css from "./GraficoDeCalibracao.module.css";

export interface PontoDeCalibracao {
  rotulo: string;
  previsto: number;
  aconteceu: number;
  jogos: number;
  veredito?: string;
}

const LADO = 320;
const MARGEM = { esquerda: 52, direita: 12, topo: 12, baixo: 36 };
const AREA = LADO - MARGEM.esquerda - MARGEM.direita;
const ALTURA = LADO - MARGEM.topo - MARGEM.baixo + 24;
const MARCAS = [0, 0.25, 0.5, 0.75, 1];
const POUCOS = 30;

const x = (v: number) => MARGEM.esquerda + v * AREA;
const y = (v: number) => MARGEM.topo + (1 - v) * ALTURA;

export function GraficoDeCalibracao({
  pontos,
  titulo,
}: {
  pontos: PontoDeCalibracao[];
  titulo: string;
}) {
  const [ativo, setAtivo] = useState<number | null>(null);
  if (!pontos.length) return null;
  const maiorN = Math.max(...pontos.map(p => p.jogos));
  // Area do ponto proporcional aos conferidos, entre 4 e 9 px de raio.
  const raio = (n: number) => 4 + 5 * Math.sqrt(n / maiorN);
  const destaque = ativo === null ? null : pontos[ativo];
  const temPoucos = pontos.some(p => p.jogos < POUCOS);

  return (
    <figure className={css.calibracao}>
      <figcaption className={css.calibracaoTitulo}>{titulo}</figcaption>
      <div className={css.calibracaoArea}>
        {/* biome-ignore lint/a11y/useSemanticElements: grupo de pontos de um svg; nao ha elemento proprio. */}
        <svg
          viewBox={`0 0 ${LADO} ${MARGEM.topo + ALTURA + MARGEM.baixo}`}
          role="group"
          aria-label={`${titulo}. A tabela abaixo tem os mesmos números.`}
          onMouseLeave={() => setAtivo(null)}
        >
          {MARCAS.map(m => (
            <g key={m} className={css.calibracaoGrade}>
              <line x1={x(0)} x2={x(1)} y1={y(m)} y2={y(m)} />
              <line x1={x(m)} x2={x(m)} y1={y(0)} y2={y(1)} />
              <text x={MARGEM.esquerda - 6} y={y(m)} dy="0.32em" textAnchor="end">
                {pct(m)}
              </text>
              <text x={x(m)} y={y(0) + 16} textAnchor="middle">
                {pct(m)}
              </text>
            </g>
          ))}
          <text className={css.calibracaoEixo} x={x(0.5)} y={y(0) + 32} textAnchor="middle">
            o que o modelo disse
          </text>
          <text
            className={css.calibracaoEixo}
            transform={`translate(10 ${y(0.5)}) rotate(-90)`}
            textAnchor="middle"
          >
            o que aconteceu
          </text>

          <line className={css.calibracaoDiagonal} x1={x(0)} y1={y(0)} x2={x(1)} y2={y(1)} />
          <text className={css.calibracaoNota} x={x(0.97)} y={y(0.97) - 6} textAnchor="end">
            calibrado
          </text>

          {pontos.map((p, i) => (
            // biome-ignore lint/a11y/noInteractiveElementToNoninteractiveRole: a dica do ponto abre no foco; o mouse e atalho.
            <g
              key={p.rotulo}
              tabIndex={0}
              role="img"
              aria-label={`${p.rotulo}: disse ${pct(p.previsto)}, aconteceu ${pct(p.aconteceu)}, ${p.jogos} conferidos`}
              className={css.calibracaoPonto}
              onMouseEnter={() => setAtivo(i)}
              onFocus={() => setAtivo(i)}
              onBlur={() => setAtivo(null)}
            >
              {/* Alvo maior que o ponto: ninguem precisa acertar 8 px. */}
              <circle
                cx={x(p.previsto)}
                cy={y(p.aconteceu)}
                r={20}
                className={css.calibracaoAlvo}
              />
              <circle
                cx={x(p.previsto)}
                cy={y(p.aconteceu)}
                r={raio(p.jogos)}
                className={p.jogos < POUCOS ? css.poucos : undefined}
              />
            </g>
          ))}
        </svg>
        {destaque && (
          <div
            className={css.calibracaoDica}
            style={
              {
                "--x": x(destaque.previsto) / LADO,
                "--y": y(destaque.aconteceu) / (MARGEM.topo + ALTURA + MARGEM.baixo),
              } as CSSProperties
            }
          >
            <b>{destaque.rotulo}</b>
            <span>{destaque.jogos} conferidos</span>
            <span>
              disse {pct(destaque.previsto)} · aconteceu {pct(destaque.aconteceu)}
            </span>
            {destaque.veredito && <span>{destaque.veredito}</span>}
          </div>
        )}
      </div>
      {temPoucos && (
        <p className={css.calibracaoLegenda}>
          Ponto vazado: menos de {POUCOS} conferidos naquela faixa, ainda mais sorte que sinal. O
          tamanho do ponto acompanha quantos foram conferidos.
        </p>
      )}
    </figure>
  );
}
