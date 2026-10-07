// Uma consulta de midia (CSS) lida pelo React: "(min-width: 1100px)" vira
// true/false e acompanha a janela. Sem matchMedia (os testes no jsdom) vale
// false.

import { useSyncExternalStore } from "react";

export function useMidia(consulta: string) {
  return useSyncExternalStore(
    aoMudar => {
      if (typeof matchMedia !== "function") return () => {};
      const m = matchMedia(consulta);
      m.addEventListener("change", aoMudar);
      return () => m.removeEventListener("change", aoMudar);
    },
    () => typeof matchMedia === "function" && matchMedia(consulta).matches,
    () => false,
  );
}
