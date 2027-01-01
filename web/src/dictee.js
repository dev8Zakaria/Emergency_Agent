// Parler au lieu d'écrire : enregistre une phrase et la rend en WAV mono 16 kHz.
// L'enregistrement s'arrête seul quand la personne se tait. Rien n'est gardé.

const FREQUENCE = 16000
const DUREE_MAX = 15000
const SILENCE_FIN = 1600 // ms sans voix après une phrase
const ATTENTE_MAX = 7000 // ms avant le premier mot

export const microPossible = () => Boolean(navigator.mediaDevices?.getUserMedia && window.MediaRecorder && window.AudioContext)

// Décide quand s'arrêter à partir du volume (0 à 1). Le seuil suit le bruit ambiant.
export function detecteur() {
  let bruit = 0.02
  let debut = null
  let derniereVoix = null
  return (volume, maintenant) => {
    debut ??= maintenant
    const parle = volume > Math.max(0.012, bruit * 2.5)
    // Le bruit de fond baisse vite et remonte lentement : une voix continue ne devient pas du « bruit ».
    bruit += (volume - bruit) * (volume < bruit ? 0.3 : 0.002)
    if (parle) derniereVoix = maintenant
    if (maintenant - debut >= DUREE_MAX) return derniereVoix ? 'fini' : 'rien'
    if (derniereVoix === null) return maintenant - debut >= ATTENTE_MAX ? 'rien' : 'attend'
    return maintenant - derniereVoix >= SILENCE_FIN ? 'fini' : 'parle'
  }
}

export function encoderWav(echantillons, frequence = FREQUENCE) {
  const vue = new DataView(new ArrayBuffer(44 + echantillons.length * 2))
  const ecrire = (position, texte) => [...texte].forEach((c, i) => vue.setUint8(position + i, c.charCodeAt(0)))
  ecrire(0, 'RIFF')
  vue.setUint32(4, 36 + echantillons.length * 2, true)
  ecrire(8, 'WAVEfmt ')
  vue.setUint32(16, 16, true)
  vue.setUint16(20, 1, true) // PCM
  vue.setUint16(22, 1, true) // mono
  vue.setUint32(24, frequence, true)
  vue.setUint32(28, frequence * 2, true)
  vue.setUint16(32, 2, true)
  vue.setUint16(34, 16, true)
  ecrire(36, 'data')
  vue.setUint32(40, echantillons.length * 2, true)
  echantillons.forEach((e, i) => vue.setInt16(44 + i * 2, Math.max(-1, Math.min(1, e)) * 0x7fff, true))
  return vue.buffer
}

async function enWav(enregistrement) {
  // Un contexte à 16 kHz convertit aussi la fréquence en décodant.
  const son = await new OfflineAudioContext(1, 1, FREQUENCE).decodeAudioData(await enregistrement.arrayBuffer())
  return encoderWav(son.getChannelData(0))
}

// Écoute une phrase. surVolume(0 à 1) anime l'écran. Renvoie { fini, arreter, annuler } ;
// « fini » donne le WAV, ou null si personne n'a parlé ou si l'écoute est annulée.
export async function ecouter(surVolume) {
  const flux = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
  })
  const contexte = new AudioContext()
  const analyse = contexte.createAnalyser()
  analyse.fftSize = 1024
  contexte.createMediaStreamSource(flux).connect(analyse)
  const enregistreur = new MediaRecorder(flux)
  const morceaux = []
  let garder = true
  enregistreur.ondataavailable = (e) => morceaux.push(e.data)
  const arret = new Promise((ok) => { enregistreur.onstop = ok })
  const stop = () => enregistreur.state !== 'inactive' && enregistreur.stop()

  const mesure = new Float32Array(analyse.fftSize)
  const suivre = detecteur()
  const minuteur = setInterval(() => {
    analyse.getFloatTimeDomainData(mesure)
    const volume = Math.sqrt(mesure.reduce((s, v) => s + v * v, 0) / mesure.length)
    surVolume(Math.min(1, volume * 6))
    const etat = suivre(volume, performance.now())
    if (etat === 'rien') garder = false
    if (etat === 'rien' || etat === 'fini') stop()
  }, 50)
  flux.getAudioTracks()[0].onended = stop // micro débranché ou autorisation retirée
  enregistreur.start()

  const fini = arret.then(() => {
    clearInterval(minuteur)
    flux.getTracks().forEach((p) => p.stop())
    contexte.close()
    return garder ? enWav(new Blob(morceaux, { type: enregistreur.mimeType })) : null
  })
  return { fini, arreter: stop, annuler: () => { garder = false; stop() } }
}
