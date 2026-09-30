// A faixa de conexao: quando a tela esta mostrando dado guardado porque a
// rede ou o servidor falhou, ela diz - e de quando e o dado. Sem ela, o
// painel sem internet parecia normal, com o placar de meia hora atras.
// Some sozinha quando a proxima leitura da certo.

import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, useSyncExternalStore } from "react";
import css from "./Conexao.module.css";

function useOnline() {
  const [online, setOnline] = useState(() => navigator.onLine);
  useEffect(() => {
    const sim = () => setOnline(true);
    const nao = () => setOnline(false);
    addEventListener("online", sim);
    addEventListener("offline", nao);
    return () => {
      removeEventListener("online", sim);
      removeEventListener("offline", nao);
    };
  }, []);
  return online;
}

// A leitura mais antiga que esta na tela por causa de uma falha (0 se
// nenhuma): a consulta falhou, mas tem o dado da vez anterior.
function useDadoVelhoDesde() {
  const cache = useQueryClient().getQueryCache();
  return useSyncExternalStore(
    avisar => cache.subscribe(avisar),
    () => {
      let desde = 0;
      for (const q of cache.getAll()) {
        const { status, data, dataUpdatedAt } = q.state;
        if (status === "error" && data !== undefined && q.getObserversCount() > 0) {
          desde = desde ? Math.min(desde, dataUpdatedAt) : dataUpdatedAt;
        }
      }
      return desde;
    },
  );
}

const hora = (ms: number) =>
  new Date(ms).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });

export function Conexao() {
  const online = useOnline();
  const desde = useDadoVelhoDesde();
  if (online && !desde) return null;
  const quando = desde ? ` Mostrando o que chegou às ${hora(desde)}.` : "";
  return (
    <div className={css.conexao} role="status">
      <span className={css.conexaoPonto} aria-hidden="true" />
      {online ? (
        <>O servidor não respondeu à última leitura.{quando} Tentando de novo sozinho.</>
      ) : (
        <>
          Sem internet.{quando || " Mostrando o que já estava guardado."} Volta sozinho quando a
          conexão voltar.
        </>
      )}
    </div>
  );
}
