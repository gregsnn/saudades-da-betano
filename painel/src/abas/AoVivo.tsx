// Aba Ao vivo: a chance andando junto com o placar. O servidor le o placar
// quando alguem esta olhando (servidor/ao_vivo.py); a tela pergunta a cada
// 30 segundos (useAoVivo, em api/consultas.ts).

import type { AoVivo, JogoAoVivo } from "../api/tipos";
import { CartaoAoVivo } from "../componentes/aovivo/CartaoAoVivo";
import { Aviso } from "../componentes/basicos";
import { EsqueletoAoVivo } from "../componentes/Esqueletos";
import { Mosaico } from "../componentes/Mosaico";
import basicosCss from "../ui/basicos.module.css";
import cartaoCss from "../ui/cartao.module.css";
import { cx } from "../ui/cx";
import { slug } from "../util/ligas";
import { hora } from "../util/numeros";
import css from "./AoVivo.module.css";

const RODANDO = new Set(["1t", "intervalo", "2t"]);

// A altura de um card do ao vivo, estimada pelo que ele mostra (Mosaico so
// precisa da proporcao): mercados, numeros e lances.
function pesoDoJogo(j: JogoAoVivo) {
  const numeros = j.estatisticas ? Object.keys(j.estatisticas).length : 0;
  const lances = j.lances?.length ?? j.eventos.length;
  return (
    190 +
    (RODANDO.has(j.fase) ? 90 : 0) +
    50 * (j.mercados?.length ?? 0) +
    (numeros ? 40 + 32 * numeros : 0) +
    (lances ? 50 + 40 * lances : 0)
  );
}

function Situacao({ dados, erro }: { dados?: AoVivo; erro?: Error | null }) {
  if (erro)
    return (
      <div className={cx(css.avStatus, css.alerta)}>O ao vivo não respondeu: {erro.message}</div>
    );
  if (!dados) return <div className={css.avStatus}>Procurando os jogos de hoje...</div>;
  if (!dados.atualizado_em) {
    return (
      <div className={css.avStatus}>
        {dados.erro
          ? `O ao vivo não está disponível (${dados.erro}).`
          : "Nenhum jogo previsto pelo painel para hoje."}
      </div>
    );
  }
  const atualizado = `Atualizado às ${hora(dados.atualizado_em)}`;
  if (dados.encerrado)
    return <div className={css.avStatus}>{atualizado}. Os jogos do dia terminaram.</div>;
  if (
    dados.proxima_leitura &&
    Date.now() > new Date(dados.proxima_leitura).getTime() + 3 * 60_000
  ) {
    return (
      <div className={cx(css.avStatus, css.alerta)}>
        {atualizado}. A próxima leitura já devia ter chegado.
      </div>
    );
  }
  return (
    <div className={css.avStatus}>
      {atualizado}.{dados.proxima_leitura && ` Próxima leitura às ${hora(dados.proxima_leitura)}.`}
    </div>
  );
}

const GRUPOS: [string, (j: JogoAoVivo) => boolean][] = [
  ["Rolando agora", j => RODANDO.has(j.fase)],
  ["Ainda vão começar", j => j.fase === "antes"],
  ["Encerrados", j => j.fase === "fim"],
  ["Adiados", j => j.fase === "adiado"],
];

export function TelaAoVivo({
  dados,
  erro,
  campeonato,
}: {
  dados?: AoVivo;
  erro?: Error | null;
  campeonato: string | null;
}) {
  const doEscolhido = (dados?.jogos ?? []).filter(j => !campeonato || slug(j.liga) === campeonato);
  const grupos = dados
    ? GRUPOS.map(([titulo, filtro]) => [titulo, doEscolhido.filter(filtro)] as const).filter(
        ([, lista]) => lista.length,
      )
    : [];
  return (
    <section>
      <Aviso>
        <b>A chance andando junto com o placar.</b> Com a aba aberta, o painel lê o placar sozinho:
        a cada gol, no intervalo, no começo do 2º tempo e no fim. Entre um evento e outro, a chance
        de agora também muda, porque o tempo passa. A coluna <b>antes</b> é a de antes do jogo; a{" "}
        <b>agora</b> já conta o placar e o tempo que falta.
        <br />
        <br />O placar chega com até um minuto de atraso, e o modelo só sabe de minuto e placar:
        expulsão, lesão e pressão em campo ficam de fora.
      </Aviso>
      <Situacao dados={dados} erro={erro} />
      {!dados && !erro && <EsqueletoAoVivo />}
      {dados?.atualizado_em &&
        (grupos.length ? (
          grupos.map(([titulo, lista]) => (
            <div key={titulo}>
              <div className={cartaoCss.avGrupo}>
                {titulo} · {lista.length}
              </div>
              <Mosaico
                itens={[...lista]}
                chave={j => j.id}
                peso={pesoDoJogo}
                recomeco={campeonato ?? ""}
                render={j => <CartaoAoVivo jogo={j} />}
              />
            </div>
          ))
        ) : (
          <div className={basicosCss.empty}>
            {campeonato
              ? "Nenhum jogo deste campeonato hoje."
              : "Nenhum jogo previsto pelo painel para hoje."}
          </div>
        ))}
    </section>
  );
}
