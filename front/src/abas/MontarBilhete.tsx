// Bilhetes > Montar o meu: o dono escolhe os jogos e os palpites, ve a chance
// de tudo bater e quanto deveria pagar, e guarda. A conta e as regras sao do
// servidor (modelo/bilhetes/a_mao.py); as pecas, de componentes/bilhetes.

import { useMemo, useState } from "react";
import { useGuardarBilhete, useJogos, usePalpites, usePrevia } from "../api/consultas";
import type { BilheteGuardado } from "../api/tipos";
import { Busca, Carregando } from "../componentes/basicos";
import {
  BarraDoBilhete,
  montarCss as css,
  type Escolha,
  JogoParaMontar,
  MeuBilhete,
  Palpites,
} from "../componentes/bilhetes/Montar";
import { ChipsDia, casaComBusca, opcoesDeDia, passaNoDia } from "../componentes/filtros";
import { useGuardado } from "../componentes/useGuardado";
import basicosCss from "../ui/basicos.module.css";

function PalpitesDe({
  id,
  escolhidas,
  aoTocar,
}: {
  id: number;
  escolhidas: string[];
  aoTocar: (chave: string, rotulo: string) => void;
}) {
  const { data, error } = usePalpites(id);
  if (!data)
    return (
      <div className={basicosCss.empty}>{error ? error.message : "Carregando os palpites…"}</div>
    );
  return <Palpites p={data} escolhidas={escolhidas} aoTocar={aoTocar} />;
}

export function MontarBilhete({ aoGuardar }: { aoGuardar: (b: BilheteGuardado) => void }) {
  const { data: jogos, error } = useJogos();
  const [escolhas, setEscolhas] = useGuardado<Escolha[]>("bilhete-meu", []);
  const [dia, setDia] = useState("");
  const [busca, setBusca] = useState("");
  const [aberto, setAberto] = useState<number | null>(null);
  const previa = usePrevia(escolhas);
  const guardar = useGuardarBilhete();

  // So os que ainda nao comecaram, do mais perto para o mais longe.
  const porComecar = useMemo(
    () =>
      (jogos ?? [])
        .filter(j => Date.parse(j.utc_date) > Date.now())
        .sort((a, b) => Date.parse(a.utc_date) - Date.parse(b.utc_date)),
    [jogos],
  );
  const dias = useMemo(() => opcoesDeDia(porComecar), [porComecar]);
  const diaAtivo = (dias.find(([d]) => d === dia) ?? dias[0])?.[0] ?? "todos";
  const lista = porComecar.filter(j => passaNoDia(j, diaAtivo) && casaComBusca(j, busca));
  if (!jogos) return <Carregando erro={error} />;

  const mudar = (novas: Escolha[]) => {
    guardar.reset();
    setEscolhas(novas);
  };
  const tirar = (e: Pick<Escolha, "fixture_id" | "chave">) =>
    escolhas.filter(x => x.fixture_id !== e.fixture_id || x.chave !== e.chave);

  return (
    <div className={css.tela}>
      <div className={css.escolher}>
        <ChipsDia opcoes={dias} atual={diaAtivo} aoTrocar={setDia} />
        <Busca valor={busca} aoTrocar={setBusca} />
        {lista.length ? (
          <div className={css.jogos}>
            {lista.map(j => {
              const id = j.fixture_id;
              const doJogo = escolhas.filter(e => e.fixture_id === id).map(e => e.chave);
              return (
                <JogoParaMontar
                  key={id}
                  j={j}
                  aberto={aberto === id}
                  escolhidos={doJogo.length}
                  aoAbrir={() => setAberto(aberto === id ? null : id)}
                >
                  <PalpitesDe
                    id={id}
                    escolhidas={doJogo}
                    aoTocar={(chave, rotulo) =>
                      mudar(
                        doJogo.includes(chave)
                          ? tirar({ fixture_id: id, chave })
                          : [
                              ...escolhas,
                              {
                                fixture_id: id,
                                chave,
                                rotulo,
                                jogo: `${j.home_short} x ${j.away_short}`,
                              },
                            ],
                      )
                    }
                  />
                </JogoParaMontar>
              );
            })}
          </div>
        ) : (
          <div className={basicosCss.empty}>Nenhum jogo com essa busca neste dia.</div>
        )}
        {escolhas.length > 0 && <BarraDoBilhete quantos={escolhas.length} />}
      </div>
      <MeuBilhete
        escolhas={escolhas}
        previa={escolhas.length ? previa.data : undefined}
        erro={(guardar.error ?? (escolhas.length ? previa.error : null))?.message}
        guardando={guardar.isPending}
        aoTirar={e => mudar(tirar(e))}
        aoGuardar={nome =>
          guardar.mutate(
            { nome, palpites: escolhas },
            {
              onSuccess: b => {
                setEscolhas([]);
                aoGuardar(b);
              },
            },
          )
        }
      />
    </div>
  );
}
