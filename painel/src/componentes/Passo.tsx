// A contagem ao vivo de um passo (escanteios, cartoes...) e a barra "5 de 6"
// das casas de aposta: usadas no card do bilhete e no do ao vivo. O passo e
// a contagem vem prontos do servidor (modelo/passos.py e
// modelo/conferencia_ao_vivo.contagens).

import type { JogoAoVivo, Passo } from "../api/tipos";
import "./bilhetes/Bilhetes.css";

// Quanto ja saiu da estatistica do passo, ao vivo; null sem o numero.
export function contagemDoPasso(p: Passo, jogo?: JogoAoVivo) {
  if (!jogo || !p.familia || jogo.fase === "antes") return null;
  const par = jogo.contagens[p.familia];
  if (!par) return null;
  return p.quem === "casa" ? par[0] : p.quem === "fora" ? par[1] : par[0] + par[1];
}

// Quanto ja saiu da linha, enchendo ate o alvo. No "mais de", verde quando
// chega; no "menos de", vermelho quando estoura.
export function BarraDaLinha({ p, n }: { p: Passo; n: number }) {
  if (!p.alvo) return null;
  const chegou = n >= p.alvo;
  const estado = p.mais ? (chegou ? "bateu" : "") : chegou ? "caiu" : "dentro";
  const texto = p.mais
    ? `${Math.min(n, p.alvo)} de ${p.alvo}`
    : chegou
      ? `${n}, passou de ${p.alvo - 1}`
      : `${n} de no máximo ${p.alvo - 1}`;
  return (
    <span className={`bt-barra ${estado}`} title={`${p.mercado}: ${n} até agora`}>
      <span className="bt-barra-trilho">
        <span className="bt-barra-cheia" style={{ width: `${Math.min(n / p.alvo, 1) * 100}%` }} />
      </span>
      <span className="bt-barra-texto">
        {texto} {p.conta ?? ""}
      </span>
    </span>
  );
}
