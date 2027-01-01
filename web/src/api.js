async function appeler(methode, chemin, corps, delai) {
  const son = corps instanceof ArrayBuffer
  const r = await fetch(chemin, {
    method: methode,
    headers: corps ? { 'Content-Type': son ? 'audio/wav' : 'application/json' } : {},
    body: son ? corps : corps ? JSON.stringify(corps) : undefined,
    signal: AbortSignal.timeout(delai),
  })
  if (!r.ok) throw Object.assign(new Error(`HTTP ${r.status}`), { statut: r.status })
  return r.status === 204 ? null : r.json()
}

export const api = {
  chat: (demande) => appeler('POST', '/chat', demande, 7000),
  transcrire: (wav, langue) => appeler('POST', `/transcrire?langue=${langue}`, wav, 15000),
  contenu: () => appeler('GET', '/contenu', null, 8000),
  sante: () => appeler('GET', '/health', null, 3000),
  position: (id, position) => appeler('PUT', `/sessions/${id}/position`, position, 9000),
  age: (id, age) => appeler('PUT', `/sessions/${id}/age`, { age }, 5000),
  bilan: (id, langue) => appeler('GET', `/sessions/${id}/bilan?langue=${langue}`, null, 9000),
}
