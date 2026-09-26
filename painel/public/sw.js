// O service worker do painel instalado. Com internet, nao muda nada: cada
// pedido vai a rede. Sem internet (metro, estadio lotado), responde com a
// ultima copia guardada, em vez de uma tela de erro. O ao vivo nunca e
// guardado: placar velho mostrado como atual seria pior que nada.
//
// Os arquivos de /assets/ tem o hash no nome e nao mudam: esses vem do
// guardado primeiro.

const GUARDADOS = "futebol-gols-v1";

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", evento => {
  evento.waitUntil((async () => {
    for (const nome of await caches.keys()) if (nome !== GUARDADOS) await caches.delete(nome);
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", evento => {
  const pedido = evento.request;
  const url = new URL(pedido.url);
  if (pedido.method !== "GET" || url.origin !== location.origin) return;
  if (url.pathname === "/api/ao-vivo") return;

  if (url.pathname.startsWith("/assets/")) {
    evento.respondWith((async () => {
      const guardado = await caches.match(pedido);
      if (guardado) return guardado;
      const resposta = await fetch(pedido);
      if (resposta.ok) (await caches.open(GUARDADOS)).put(pedido, resposta.clone());
      return resposta;
    })());
    return;
  }

  evento.respondWith((async () => {
    try {
      const resposta = await fetch(pedido);
      if (resposta.ok) (await caches.open(GUARDADOS)).put(pedido, resposta.clone());
      return resposta;
    } catch (erro) {
      const guardado = await caches.match(pedido, { ignoreSearch: true });
      if (guardado) return guardado;
      throw erro;
    }
  })());
});
