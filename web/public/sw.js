// Garde l'application, les fiches et les audios sur le téléphone : le guidage par
// boutons continue sans réseau. Les conversations (/chat, /sessions) ne sont jamais gardées.
const CACHE = 'secours-v4'
const INTERDIT = ['/chat', '/transcrire', '/sessions', '/health', '/docs', '/openapi.json']

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(['/', '/contenu', '/manifest.webmanifest', '/icone.svg'])))
  self.skipWaiting()
})

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys().then((cles) => Promise.all(cles.filter((c) => c !== CACHE).map((c) => caches.delete(c))))
      .then(() => self.clients.claim()),
  )
})

// La page envoie la liste des audios de la langue choisie, téléchargés d'avance.
self.addEventListener('message', (e) => {
  if (e.data?.type !== 'precharger') return
  e.waitUntil(
    caches.open(CACHE).then(async (c) => {
      for (const url of e.data.urls) {
        if (!(await c.match(url))) await c.add(url).catch(() => {})
      }
    }),
  )
})

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url)
  if (e.request.method !== 'GET' || url.origin !== location.origin) return
  if (INTERDIT.some((p) => url.pathname.startsWith(p))) return
  // Noms de fichiers liés au contenu : le cache est toujours juste.
  const immuable = url.pathname.startsWith('/assets/') || url.pathname.startsWith('/audio/')
  e.respondWith(immuable ? cacheDabord(e.request) : reseauDabord(e.request))
})

async function cacheDabord(requete) {
  const cache = await caches.open(CACHE)
  const trouve = await cache.match(requete.url)
  if (trouve) return trouve
  const reponse = await fetch(requete.url)
  if (reponse.status === 200) cache.put(requete.url, reponse.clone())
  return reponse
}

async function reseauDabord(requete) {
  const cache = await caches.open(CACHE)
  const cle = requete.mode === 'navigate' ? '/' : requete.url
  try {
    const reponse = await fetch(requete, { signal: AbortSignal.timeout(4000) })
    if (!reponse.ok) return (await cache.match(cle)) ?? reponse // serveur en panne
    cache.put(cle, reponse.clone())
    return reponse
  } catch (erreur) {
    const trouve = await cache.match(cle)
    if (trouve) return trouve
    throw erreur
  }
}
