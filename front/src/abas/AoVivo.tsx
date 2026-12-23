// Aba Ao vivo: a chance andando junto com o placar. O servidor le o placar
// quando alguem esta olhando (servidor/ao_vivo.py), a cada 20 segundos com
// jogo rolando; a tela pergunta a cada 10 (useAoVivo, em api/consultas.ts).
//
// Os jogos de hoje numa lista (os que rolam primeiro) e, ao lado, o painel do
// jogo escolhido - o mesmo desenho da aba Jogos.

import type { AoVivo, JogoAoVivo } from "../api/tipos";
import { LinhaAoVivo } from "../componentes/aovivo/LinhaAoVivo";
import { PainelAoVivo } from "../componentes/aovivo/PainelAoVivo";
import { ComoLer } from "../componentes/basicos";
import { EsqueletoAoVivo } from "../componentes/Esqueletos";
import listaCss from "../componentes/jogo/Lista.module.css";
import { Lista } from "../componentes/Lista";
import { useAgora, useAtrasada } from "../componentes/useAtrasada";
import { useEscolhido } from "../componentes/useEscolhido";
import basicosCss from "../ui/basicos.module.css";
import { cx } from "../ui/cx";
import { slug } from "../util/ligas";
import { hora } from "../util/numeros";
import css from "./AoVivo.module.css";

// "ha 12 s", "ha 3 min": quanto tempo tem o placar que esta na tela.
function haQuanto(iso: string, agora: number) {
  const segundos = Math.max(0, Math.round((agora - new Date(iso).getTime()) / 1000));
  if (segundos < 90) return `há ${segundos} s`;
  if (segundos < 90 * 60) return `há ${Math.round(segundos / 60)} min`;
  if (segundos < 48 * 3600) return `há ${Math.round(segundos / 3600)} h`;
  return `há ${Math.round(segundos / 86400)} dias`;
}

function Situacao({ dados, erro }: { dados?: AoVivo; erro?: Error | null }) {
  const agora = useAgora(1000);
  const atrasada = useAtrasada(dados);
  if (erro)
    return (
      <div className={cx(css.avStatus, css.alerta)}>
        O ao vivo não respondeu; a tela tenta de novo sozinha. ({erro.message})
      </div>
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
  const atualizado = `Atualizado ${haQuanto(dados.atualizado_em, agora)} (às ${hora(dados.atualizado_em)})`;
  if (dados.encerrado)
    return <div className={css.avStatus}>{atualizado}. Os jogos do dia terminaram.</div>;
  if (atrasada) {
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
  ["Rolando agora", j => j.rolando],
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
  // Com a leitura vencida nao se diz "agora", e o relogio perde a cor.
  const parada = useAtrasada(dados);
  const doEscolhido = (dados?.jogos ?? []).filter(j => !campeonato || slug(j.liga) === campeonato);
  const grupos = dados
    ? GRUPOS.map(([titulo, filtro]) => [titulo, doEscolhido.filter(filtro)] as const).filter(
        ([, lista]) => lista.length,
      )
    : [];
  const todos = grupos.flatMap(([, lista]) => lista);

  const { ativo, emTelaCheia, painel, escolher, fechar } = useEscolhido(todos, j => j.id);

  return (
    <section>
      <ComoLer>
        <b>A chance andando junto com o placar.</b> Com a aba aberta, o painel lê o placar sozinho:
        a cada gol, no intervalo, no começo do 2º tempo e no fim. Entre um evento e outro, a chance
        de agora também muda, porque o tempo passa. A coluna <b>antes</b> é a de antes do jogo; a{" "}
        <b>agora</b> já conta o placar e o tempo que falta.
        <br />
        <br />O relógio anda sozinho. O gol aparece até uns 2 minutos depois, que é quando a fonte
        avisa, e o modelo só sabe de minuto e placar: expulsão, lesão e pressão em campo ficam de
        fora.
      </ComoLer>
      <Situacao dados={dados} erro={erro} />
      {!dados && !erro && <EsqueletoAoVivo />}
      {dados?.atualizado_em &&
        (todos.length ? (
          <div className={cx(listaCss.tela, listaCss.semFiltros, parada ? css.parada : undefined)}>
            <Lista>
              {grupos.map(([titulo, lista]) => (
                <details key={titulo} className={listaCss.grupo} open>
                  <summary>
                    <span className={listaCss.grupoNome}>
                      {parada && titulo === "Rolando agora" ? "Rolando na última leitura" : titulo}
                    </span>
                    <span className={listaCss.grupoN}>{lista.length}</span>
                  </summary>
                  {lista.map(j => (
                    <LinhaAoVivo
                      key={j.id}
                      jogo={j}
                      ativa={j.id === ativo?.id}
                      aoEscolher={() => escolher(j.id)}
                    />
                  ))}
                </details>
              ))}
            </Lista>
            <section
              ref={painel}
              aria-label="Detalhes do jogo"
              // biome-ignore lint/a11y/noNoninteractiveTabindex: regiao rolavel, o teclado precisa chegar nela
              tabIndex={0}
              className={cx(listaCss.painelCol, emTelaCheia ? listaCss.aberto : undefined)}
            >
              {ativo && <PainelAoVivo key={ativo.id} jogo={ativo} aoFechar={fechar} />}
            </section>
          </div>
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
