// Aba Ao vivo: a chance andando junto com o placar. O servidor le o placar
// quando alguem esta olhando (servidor/ao_vivo.py), a cada 30 segundos com
// jogo rolando; a tela pergunta a cada 10 (useAoVivo, em api/consultas.ts).

import { useEffect, useState } from "react";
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
        <br />O placar chega com uns 20 a 40 segundos de atraso, e o modelo só sabe de minuto e
        placar: expulsão, lesão e pressão em campo ficam de fora.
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
