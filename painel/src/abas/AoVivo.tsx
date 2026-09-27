// Aba Ao vivo: a chance andando junto com o placar. O servidor le o placar
// quando alguem esta olhando (servidor/ao_vivo.py); a tela pergunta a cada
// 30 segundos (useAoVivo, em api/consultas.ts).

import type { AoVivo, JogoAoVivo } from "../api/tipos";
import { Aviso } from "../componentes/basicos";
import { Estatisticas, LinhaDoTempo } from "../componentes/LancesAoVivo";
import { abrirJogo } from "../componentes/ModalDoJogo";
import { slug } from "../util/ligas";
import { hora, pct, sinal } from "../util/numeros";

const RODANDO = new Set(["1t", "intervalo", "2t"]);

export function temJogoRolando(dados?: AoVivo) {
  return !!dados?.jogos.some(j => RODANDO.has(j.fase));
}

function Diferenca({ antes, agora }: { antes: number; agora: number }) {
  const pontos = Math.round((agora - antes) * 100);
  if (Math.abs(pontos) < 1) return <span className="av-igual">=</span>;
  return <span className={pontos > 0 ? "av-sobe" : "av-desce"}>{sinal(pontos)}</span>;
}

function Mercados({ jogo, mercados }: { jogo: JogoAoVivo; mercados: NonNullable<AoVivo["mercados"]> }) {
  const fim = jogo.fase === "fim";
  return (
    <table className="av-mercados">
      <thead><tr><th>mercado</th><th>antes</th><th>agora</th></tr></thead>
      <tbody>
        {mercados.map(m => {
          const antes = jogo.antes[m.chave] ?? 0;
          const agora = jogo.agora[m.chave] ?? 0;
          return (
            <tr key={m.chave}>
              <td>{m.rotulo.replace("{casa}", jogo.casa).replace("{fora}", jogo.fora)}</td>
              <td>{pct(antes)}</td>
              <td className="agora">{fim ? (agora ? "bateu" : "não") : pct(agora)}
                {!fim && <Diferenca antes={antes} agora={agora} />}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function Eventos({ jogo }: { jogo: JogoAoVivo }) {
  if (!jogo.eventos.length) return null;
  return (
    <ul className="av-eventos">
      {[...jogo.eventos].reverse().map((e, i) => (
        <li key={i}>
          <span className="quando">{e.minuto || hora(e.quando)}</span>
          <span className={e.tipo.startsWith("gol") ? "gol" : ""}>{e.texto} · {e.placar[0]}x{e.placar[1]}</span>
          <span className="numeros">{e.tipo === "fim" ? ""
            : `+2.5 ${pct(e.chances.over_2_5 ?? 0)} · ambas ${pct(e.chances.btts ?? 0)}`}</span>
        </li>
      ))}
    </ul>
  );
}

function Card({ jogo, mercados }: { jogo: JogoAoVivo; mercados: NonNullable<AoVivo["mercados"]> }) {
  const rolando = RODANDO.has(jogo.fase);
  const a = jogo.agora;
  return (
    <div className={`av-card${rolando ? " rolando" : ""}`}>
      <div className="av-topo">
        <span>{jogo.liga}{jogo.placar_1t && ` · 1º tempo ${jogo.placar_1t[0]}x${jogo.placar_1t[1]}`}</span>
        <span className="av-minuto">{jogo.fase === "antes" ? `começa às ${hora(jogo.inicio)}` : jogo.minuto}</span>
      </div>
      <div className="av-placar">
        <span className="av-time">{jogo.casa}</span>
        <span className="av-gols">{jogo.placar[0]} – {jogo.placar[1]}</span>
        <span className="av-time fora">{jogo.fora}</span>
      </div>
      {rolando && (
        <div className="av-resumo">Ainda devem sair <b>{(a.gols_restantes ?? 0).toFixed(1)}</b> gols ·
          próximo gol: {jogo.casa} <b>{pct(a.proximo_gol_casa ?? 0)}</b>, {jogo.fora}{" "}
          <b>{pct(a.proximo_gol_fora ?? 0)}</b>, nenhum <b>{pct(a.sem_mais_gols ?? 0)}</b></div>
      )}
      <Mercados jogo={jogo} mercados={mercados} />
      <Estatisticas e={jogo.estatisticas} />
      {/* A linha do tempo do FotMob e inteira; sem ela (jogo sem par no
          FotMob, ou ainda chegando), a dos eventos que o servidor viu. */}
      {jogo.lances?.length ? <LinhaDoTempo lances={jogo.lances} eventos={jogo.eventos} /> : <Eventos jogo={jogo} />}
      {jogo.fase === "fim" && (
        <button className="av-ver-jogo" onClick={() => abrirJogo(jogo.id)}>ver o jogo completo ›</button>
      )}
    </div>
  );
}

function Situacao({ dados, erro }: { dados?: AoVivo; erro?: Error | null }) {
  if (erro) return <div className="av-status alerta">O ao vivo não respondeu: {erro.message}</div>;
  if (!dados) return <div className="av-status">Procurando os jogos de hoje...</div>;
  if (!dados.atualizado_em) {
    return <div className="av-status">{dados.erro
      ? `O ao vivo não está disponível (${dados.erro}).`
      : "Nenhum jogo previsto pelo painel para hoje."}</div>;
  }
  const atualizado = `Atualizado às ${hora(dados.atualizado_em)}`;
  if (dados.encerrado) return <div className="av-status">{atualizado}. Os jogos do dia terminaram.</div>;
  if (dados.proxima_leitura && Date.now() > new Date(dados.proxima_leitura).getTime() + 3 * 60_000) {
    return <div className="av-status alerta">{atualizado}. A próxima leitura já devia ter chegado.</div>;
  }
  return (
    <div className="av-status">{atualizado}.
      {dados.proxima_leitura && ` Próxima leitura às ${hora(dados.proxima_leitura)}.`}</div>
  );
}

const GRUPOS: [string, (j: JogoAoVivo) => boolean][] = [
  ["Rolando agora", j => RODANDO.has(j.fase)],
  ["Ainda vão começar", j => j.fase === "antes"],
  ["Encerrados", j => j.fase === "fim"],
  ["Adiados", j => j.fase === "adiado"],
];

export function TelaAoVivo({ dados, erro, campeonato }: {
  dados?: AoVivo; erro?: Error | null; campeonato: string | null;
}) {
  const doEscolhido = (dados?.jogos ?? []).filter(j => !campeonato || slug(j.liga) === campeonato);
  const grupos = dados
    ? GRUPOS.map(([titulo, filtro]) => [titulo, doEscolhido.filter(filtro)] as const)
        .filter(([, lista]) => lista.length)
    : [];
  return (
    <section>
      <Aviso>
        <b>A chance andando junto com o placar.</b> Com a aba aberta, o painel
        lê o placar sozinho: a cada gol, no intervalo, no começo do 2º tempo e no
        fim. Entre um evento e outro, a chance de agora também muda, porque o
        tempo passa. A coluna <b>antes</b> é a de antes do jogo; a <b>agora</b>{" "}
        já conta o placar e o tempo que falta.
        <br /><br />
        O placar chega com até um minuto de atraso, e o modelo só sabe de minuto
        e placar: expulsão, lesão e pressão em campo ficam de fora.
      </Aviso>
      <Situacao dados={dados} erro={erro} />
      {dados?.atualizado_em && (grupos.length
        ? grupos.map(([titulo, lista]) => (
            <div key={titulo}>
              <div className="av-grupo">{titulo} · {lista.length}</div>
              <div className="av-grade">
                {lista.map(j => <Card key={j.id} jogo={j} mercados={dados.mercados ?? []} />)}
              </div>
            </div>
          ))
        : <div className="empty">{campeonato
            ? "Nenhum jogo deste campeonato hoje."
            : "Nenhum jogo previsto pelo painel para hoje."}</div>)}
    </section>
  );
}
