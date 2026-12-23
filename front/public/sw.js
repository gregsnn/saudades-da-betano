// O service worker do painel instalado. Com internet, nao muda nada: cada
// pedido vai a rede. Sem internet (metro, estadio lotado), responde com a
// ultima copia guardada, em vez de uma tela de erro. O ao vivo e a cotacao nunca sao
// guardados: placar ou preco velho mostrado como atual seria pior que nada.
//
// Os arquivos de /assets/ tem o hash no nome e nao mudam: esses vem do
// guardado primeiro.

// v2 (28/09/2026): a v1 guardava cada jogo aberto e cada versao da tela
// para sempre; trocar o nome apaga ela inteira na ativacao.
const GUARDADOS = "futebol-gols-v2";
// Quantos de cada tipo ficam guardados, dos mais novos: as versoes da tela
// (cada publicacao tem o seu /assets/index-<hash>.js e .css) e os jogos
// abertos (/api/jogos/<id>).
const LIMITES = [["/assets/", 6], ["/api/jogos/", 40]];

// Guarda a resposta e apaga os mais antigos do mesmo tipo alem do limite
// (o cache devolve as chaves na ordem em que entraram).
async function guardar(pedido, resposta) {
  const caixa = await caches.open(GUARDADOS);
  await caixa.put(pedido, resposta);
  const caminho = new URL(pedido.url).pathname;
  const limite = LIMITES.find(([prefixo]) => caminho.startsWith(prefixo));
  if (!limite) return;
  const [prefixo, maximo] = limite;
  const doTipo = (await caixa.keys()).filter(p => new URL(p.url).pathname.startsWith(prefixo));
  for (const velho of doTipo.slice(0, Math.max(0, doTipo.length - maximo))) await caixa.delete(velho);
}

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
  if (url.pathname === "/api/ao-vivo" || url.pathname.startsWith("/api/cotacao/")) return;

  if (url.pathname.startsWith("/assets/")) {
    evento.respondWith((async () => {
      const guardado = await caches.match(pedido);
      if (guardado) return guardado;
      const resposta = await fetch(pedido);
      if (resposta.ok) await guardar(pedido, resposta.clone());
      return resposta;
    })());
    return;
  }

  evento.respondWith((async () => {
    try {
      const resposta = await fetch(pedido);
      if (resposta.ok) evento.waitUntil(guardar(pedido, resposta.clone()));
      return resposta;
    } catch (erro) {
      const guardado = await caches.match(pedido, { ignoreSearch: true });
      if (guardado) return guardado;
      throw erro;
    }
  })());
});
