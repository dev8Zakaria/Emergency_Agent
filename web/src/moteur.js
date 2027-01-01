// Guidage sans réseau : suit les mêmes fiches que le serveur, avec les boutons seulement.
// Fonctions pures, testées dans moteur.test.js.

export function resoudre(contenu, protocole, cible) {
  if (!cible.startsWith('protocole:')) return { protocole, etape: cible }
  const [, id, etape] = cible.split(':')
  return { protocole: id, etape: etape ?? fiche(contenu, id).debut }
}

const ORDRE = ['oui', 'non', 'ne_sait_pas', 'fait', 'aggravation']

const fiche = (contenu, id) => contenu.protocoles.find((p) => p.id === id)

export function avancer(contenu, position, bouton) {
  const choisie = fiche(contenu, bouton)
  if (choisie) return { protocole: choisie.id, etape: choisie.debut }
  if (!position) return null
  const cible = fiche(contenu, position.protocole)?.etapes[position.etape]?.suite[bouton]
  return cible ? resoudre(contenu, position.protocole, cible) : position
}

// Même forme que la réponse de POST /chat.
export function afficher(contenu, position, langue) {
  const ligne = (texte, audio) => ({ texte: texte[langue], langue, audio: audio[langue] })
  const numeros_urgence = contenu.numeros_urgence.map((n) => ({ numero: n.numero, nom: n.nom[langue] }))
  if (!position || !fiche(contenu, position.protocole)?.etapes[position.etape]) {
    return {
      langue, numeros_urgence, lignes: [ligne(contenu.accueil.texte, contenu.accueil.audio)],
      protocole: null, etape: null, boutons: scenarios(contenu, langue), termine: false, action: 'accueil',
    }
  }
  const p = fiche(contenu, position.protocole)
  const e = p.etapes[position.etape]
  return {
    langue,
    numeros_urgence,
    lignes: [ligne(e.texte, e.audio)],
    protocole: { id: p.id, titre: p.titre[langue], version: p.version, statut: p.statut, sources: p.sources },
    etape: { id: position.etape, type: e.type, pictogramme: e.pictogramme, metronome: e.metronome, telephone: e.telephone },
    boutons: ORDRE.filter((r) => r in e.suite).map((valeur) => ({ valeur, texte: (e.boutons?.[valeur] ?? contenu.boutons[valeur])[langue] })),
    termine: e.type === 'fin',
    action: 'avancer',
  }
}

// Situations rangées par famille, dans l'ordre de l'écran d'accueil.
export const scenarios = (contenu, langue) =>
  Object.entries(contenu.groupes).flatMap(([groupe, ids]) =>
    ids.map((id) => ({ valeur: id, texte: fiche(contenu, id).titre[langue], groupe })))

export function audiosDe(contenu, langue) {
  return [
    contenu.accueil.audio[langue],
    ...contenu.protocoles.flatMap((p) => Object.values(p.etapes).map((e) => e.audio[langue])),
  ].filter(Boolean)
}

// Nombre d'étapes jusqu'à la fin par le chemin le plus court : sert à la barre de progression.
export function restantes(contenu, position) {
  const vues = new Set()
  let couche = [position]
  for (let n = 0; couche.length; n++) {
    const suivantes = []
    for (const p of couche) {
      const cle = `${p.protocole}:${p.etape}`
      if (vues.has(cle)) continue
      vues.add(cle)
      const etape = fiche(contenu, p.protocole).etapes[p.etape]
      if (etape.type === 'fin') return n
      for (const cible of Object.values(etape.suite)) suivantes.push(resoudre(contenu, p.protocole, cible))
    }
    couche = suivantes
  }
  return 0
}

// Nom affiché d'une étiquette comprise par l'agent : une situation ou une réponse.
export const nomEtiquette = (contenu, label, langue) =>
  (fiche(contenu, label)?.titre ?? contenu.boutons[label])?.[langue]
