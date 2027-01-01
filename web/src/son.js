// Voix des consignes et rythme du massage cardiaque.

let lecteur = null
let contexte = null

export function arreterVoix() {
  lecteur?.pause()
  lecteur = null
  window.speechSynthesis?.cancel()
}

function lireFichier(url) {
  return new Promise((fini, echec) => {
    const a = new Audio(url)
    lecteur = a
    a.onended = fini
    a.onerror = () => echec(new Error('audio illisible'))
    a.play().catch(echec)
  })
}

// Sans enregistrement, la voix de l'appareil : marocaine pour la darija si elle existe (Edge en a deux).
const CODES = { fr: ['fr-FR', 'fr'], ar: ['ar-SA', 'ar'], darija: ['ar-MA', 'ar'] }
window.speechSynthesis?.getVoices() // la liste se charge au premier appel

function voixAppareil(langue) {
  const voix = window.speechSynthesis?.getVoices() ?? []
  for (const code of CODES[langue]) {
    const trouvee = voix.find((v) => v.lang.replace('_', '-').startsWith(code))
    if (trouvee) return trouvee
  }
}

function lireSynthese({ texte, langue }) {
  const voix = voixAppareil(langue)
  if (!voix) return Promise.reject(new Error('pas de voix'))
  return new Promise((fini, echec) => {
    const u = new SpeechSynthesisUtterance(texte)
    u.voice = voix
    u.lang = voix.lang
    u.onend = fini
    u.onerror = (e) => echec(Object.assign(new Error(e.error), { name: e.error === 'not-allowed' ? 'NotAllowedError' : 'Error' }))
    window.speechSynthesis.speak(u)
  })
}

// Lit les phrases l'une après l'autre. Renvoie « lu », « interrompu », « bloque » ou « muet ».
export async function lire(lignes, signal) {
  arreterVoix()
  signal.addEventListener('abort', arreterVoix, { once: true })
  for (const l of lignes) {
    if (signal.aborted) return 'interrompu'
    try {
      if (l.audio) {
        await lireFichier(l.audio).catch((e) => {
          if (e.name === 'NotAllowedError' || signal.aborted) throw e
          return lireSynthese(l)
        })
      } else await lireSynthese(l)
    } catch (e) {
      if (signal.aborted) return 'interrompu'
      return e.name === 'NotAllowedError' ? 'bloque' : 'muet'
    }
  }
  return signal.aborted ? 'interrompu' : 'lu'
}

// Programme les battements sur l'horloge audio : le rythme reste juste même si l'écran rame.
export function demarrerRythme(parMinute, surBattement, volume) {
  contexte ??= new AudioContext()
  contexte.resume()
  const intervalle = 60 / parMinute
  let prochain = contexte.currentTime + 0.1
  const minuteur = setInterval(() => {
    while (prochain < contexte.currentTime + 0.15) {
      const o = contexte.createOscillator()
      const g = contexte.createGain()
      o.frequency.value = 880
      g.gain.setValueAtTime(volume(), prochain)
      g.gain.exponentialRampToValueAtTime(0.001, prochain + 0.07)
      o.connect(g).connect(contexte.destination)
      o.start(prochain)
      o.stop(prochain + 0.08)
      setTimeout(surBattement, Math.max(0, (prochain - contexte.currentTime) * 1000))
      prochain += intervalle
    }
  }, 40)
  return () => clearInterval(minuteur)
}
