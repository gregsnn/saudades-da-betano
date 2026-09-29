// Junta classes, pulando as vazias: cx(s.bt, aberto && s.aberta, s[estado]).
export function cx(...classes: (string | false | null | undefined)[]) {
  return classes.filter(Boolean).join(" ");
}
