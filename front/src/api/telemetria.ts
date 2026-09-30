// O que a tela conta ao servidor (POST /api/telemetria), para a gente saber
// do que a pessoa viu sem ela precisar reclamar: os erros de desenho (as
// barreiras) e os soltos do navegador, e as medidas de como a tela anda
// (Core Web Vitals, pela web-vitals do Google): quanto demora para o
// principal aparecer (LCP), quanto um toque demora para responder (INP),
// quanto a tela pula (CLS), e o primeiro byte e o primeiro desenho.
//
// Vai por sendBeacon: nao atrasa nada e sai mesmo se a pagina estiver
// fechando. Falhou, paciencia - telemetria nunca pode derrubar a tela.

import { type Metric, onCLS, onFCP, onINP, onLCP, onTTFB } from "web-vitals";

type Evento =
  | { tipo: "erro"; onde: string; mensagem: string; pagina: string }
  | { tipo: "medida"; nome: string; valor: number; nota: string; pagina: string };

// No maximo isto de erros por visita: um erro que se repete a cada 30 s nao
// pode virar uma enxurrada de avisos.
const MAXIMO_DE_ERROS = 10;
let erros = 0;

export function enviar(evento: Evento) {
  try {
    const corpo = JSON.stringify(evento);
    if (
      !navigator.sendBeacon?.("/api/telemetria", new Blob([corpo], { type: "application/json" }))
    ) {
      void fetch("/api/telemetria", {
        method: "POST",
        body: corpo,
        keepalive: true,
        headers: { "Content-Type": "application/json" },
      }).catch(() => {});
    }
  } catch {
    // sem telemetria, segue
  }
}

export function avisarErro(onde: string, erro: unknown) {
  if (erros >= MAXIMO_DE_ERROS) return;
  erros += 1;
  const mensagem = erro instanceof Error ? erro.message : String(erro);
  enviar({
    tipo: "erro",
    onde,
    mensagem: mensagem.slice(0, 300),
    pagina: location.hash || "#jogos",
  });
}

// Os erros que escapam das barreiras: codigo fora do desenho (um clique, uma
// promessa sem catch).
export function vigiarErrosSoltos() {
  addEventListener("error", e => avisarErro("janela", e.error ?? e.message));
  addEventListener("unhandledrejection", e => avisarErro("promessa", e.reason));
}

// Cada medida sai uma vez por visita, quando o navegador a fecha (o INP e o
// CLS so fecham quando a pessoa sai da pagina ou esconde a aba).
export function medirComoATelaAnda() {
  const mandar = (m: Metric) =>
    enviar({
      tipo: "medida",
      nome: m.name,
      valor: Math.round(m.value * 1000) / 1000,
      nota: m.rating,
      pagina: location.hash || "#jogos",
    });
  onLCP(mandar);
  onINP(mandar);
  onCLS(mandar);
  onFCP(mandar);
  onTTFB(mandar);
}
