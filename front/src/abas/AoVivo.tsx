// Aba Ao vivo: a chance andando junto com o placar. O servidor le o placar
// quando alguem esta olhando (servidor/ao_vivo.py), a cada 30 segundos com
// jogo rolando; a tela pergunta a cada 10 (useAoVivo, em api/consultas.ts).
//
// Os jogos de hoje numa lista (os que rolam primeiro) e, ao lado, o painel do
// jogo escolhido - o mesmo desenho da aba Jogos.

import { useEffect, useState } from "react";
import type { AoVivo, JogoAoVivo } from "../api/tipos";
import { LinhaAoVivo } from "../componentes/aovivo/LinhaAoVivo";
import { PainelAoVivo } from "../componentes/aovivo/PainelAoVivo";
import { Aviso } from "../componentes/basicos";
import { EsqueletoAoVivo } from "../componentes/Esqueletos";
import listaCss from "../componentes/jogo/Lista.module.css";
import { useMidia } from "../componentes/midia";
import basicosCss from "../ui/basicos.module.css";
import { cx } from "../ui/cx";
import { slug } from "../util/ligas";
import { hora } from "../util/numeros";
import css from "./AoVivo.module.css";

const RODANDO = new Set(["1t", "intervalo", "2t"]);

// O relogio da tela, para o "atualizado ha X s" andar entre uma resposta e
// outra.
function useAgora(aCada: number) {
  const [agora, setAgora] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setAgora(Date.now()), aCada);
    return () => clearInterval(id);
  }, [aCada]);
  return agora;
}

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
  const atualizado = `Atualizado ${haQuanto(dados.atualizado_em, agora)} (às ${hora(dados.atualizado_em)})`;
  if (dados.encerrado)
    return <div className={css.avStatus}>{atualizado}. Os jogos do dia terminaram.</div>;
  if (dados.proxima_leitura && agora > new Date(dados.proxima_leitura).getTime() + 3 * 60_000) {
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
  const [escolhido, setEscolhido] = useState<number | null>(null);
  const largo = useMidia("(min-width: 1100px)");
  const doEscolhido = (dados?.jogos ?? []).filter(j => !campeonato || slug(j.liga) === campeonato);
  const grupos = dados
    ? GRUPOS.map(([titulo, filtro]) => [titulo, doEscolhido.filter(filtro)] as const).filter(
        ([, lista]) => lista.length,
      )
    : [];
  const todos = grupos.flatMap(([, lista]) => lista);

  // O jogo aberto no painel: o que a pessoa escolheu, se ainda esta na lista
  // (a leitura nova traz o jogo atualizado, com o mesmo id); em tela larga,
  // na falta dele, o primeiro - para o painel nao ficar vazio.
  const escolhidoNaLista = todos.find(j => j.id === escolhido) ?? null;
  const ativo = escolhidoNaLista ?? (largo ? (todos[0] ?? null) : null);
  const emTelaCheia = escolhidoNaLista !== null && !largo;

  // O painel por cima da lista (celular): a pagina de tras nao rola.
  useEffect(() => {
    if (!emTelaCheia) return;
    document.body.classList.add("gaveta-aberta");
    return () => document.body.classList.remove("gaveta-aberta");
  }, [emTelaCheia]);

  return (
    <section>
      <details className={css.comoLer}>
        <summary>Como ler esta aba</summary>
        <Aviso>
          <b>A chance andando junto com o placar.</b> Com a aba aberta, o painel lê o placar
          sozinho: a cada gol, no intervalo, no começo do 2º tempo e no fim. Entre um evento e
          outro, a chance de agora também muda, porque o tempo passa. A coluna <b>antes</b> é a de
          antes do jogo; a <b>agora</b> já conta o placar e o tempo que falta.
          <br />
          <br />O placar chega com uns 20 a 40 segundos de atraso, e o modelo só sabe de minuto e
          placar: expulsão, lesão e pressão em campo ficam de fora.
        </Aviso>
      </details>
      <Situacao dados={dados} erro={erro} />
      {!dados && !erro && <EsqueletoAoVivo />}
      {dados?.atualizado_em &&
        (todos.length ? (
          <div className={cx(listaCss.tela, listaCss.semFiltros)}>
            <div className={listaCss.lista}>
              {grupos.map(([titulo, lista]) => (
                <details key={titulo} className={listaCss.grupo} open>
                  <summary>
                    <span className={listaCss.grupoNome}>{titulo}</span>
                    <span className={listaCss.grupoN}>{lista.length}</span>
                  </summary>
                  {lista.map(j => (
                    <LinhaAoVivo
                      key={j.id}
                      jogo={j}
                      ativa={j.id === ativo?.id}
                      aoEscolher={() => setEscolhido(j.id)}
                    />
                  ))}
                </details>
              ))}
            </div>
            <aside className={cx(listaCss.painelCol, emTelaCheia ? listaCss.aberto : undefined)}>
              {ativo && (
                <PainelAoVivo key={ativo.id} jogo={ativo} aoFechar={() => setEscolhido(null)} />
              )}
            </aside>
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
