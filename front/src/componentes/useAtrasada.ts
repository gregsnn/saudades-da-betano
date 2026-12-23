// O relogio da tela e a leitura ao vivo que venceu: a aba Ao vivo e o ponto do
// menu param de dizer "agora" quando a proxima leitura ja devia ter chegado.

import { useEffect, useState } from "react";
import type { AoVivo } from "../api/tipos";

// O relogio da tela, para o "atualizado ha X s" andar entre uma resposta e
// outra.
export function useAgora(aCada: number) {
  const [agora, setAgora] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setAgora(Date.now()), aCada);
    return () => clearInterval(id);
  }, [aCada]);
  return agora;
}

// Com 3 minutos de folga.
export function useAtrasada(dados?: AoVivo) {
  const agora = useAgora(15_000);
  return (
    !!dados?.proxima_leitura &&
    !dados.encerrado &&
    agora > new Date(dados.proxima_leitura).getTime() + 3 * 60_000
  );
}
