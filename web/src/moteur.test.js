import assert from 'node:assert/strict'
import { test } from 'node:test'
import { detecteur, encoderWav } from './dictee.js'
import { afficher, audiosDe, avancer, nomEtiquette, restantes } from './moteur.js'

const t = (x) => ({ fr: x, ar: `ar ${x}`, darija: `da ${x}` })
const etape = (type, suite = {}) => ({ type, suite, texte: t(type), audio: { fr: null, ar: '/audio/ar/x.mp3', darija: '/audio/darija/x.mp3' } })
const contenu = {
  numeros_urgence: [{ numero: '141', nom: t('SAMU') }],
  accueil: { texte: t('accueil'), audio: { fr: null, ar: null } },
  boutons: { oui: t('Oui'), non: t('Non'), ne_sait_pas: t('?'), fait: t('Fait') },
  groupes: { vital: ['b'], accident: ['a'] },
  protocoles: [
    { id: 'a', titre: t('A'), version: '1', statut: 'valide', sources: [], debut: 'q',
      etapes: { q: etape('question', { oui: 'f', non: 'protocole:b:z', ne_sait_pas: 'protocole:b' }), f: etape('fin') } },
    { id: 'b', titre: t('B'), version: '1', statut: 'valide', sources: [], debut: 'y',
      etapes: { y: etape('consigne', { fait: 'z' }), z: etape('fin') } },
  ],
}

test('démarre, avance et change de fiche comme le serveur', () => {
  const debut = avancer(contenu, null, 'a')
  assert.deepEqual(debut, { protocole: 'a', etape: 'q' })
  assert.deepEqual(avancer(contenu, debut, 'oui'), { protocole: 'a', etape: 'f' })
  assert.deepEqual(avancer(contenu, debut, 'non'), { protocole: 'b', etape: 'z' })
  assert.deepEqual(avancer(contenu, debut, 'ne_sait_pas'), { protocole: 'b', etape: 'y' })
})

test('un bouton inconnu ne fait pas bouger', () => {
  const p = { protocole: 'a', etape: 'q' }
  assert.equal(avancer(contenu, p, 'fait'), p)
  assert.equal(avancer(contenu, null, 'oui'), null)
})

test('la darija est affichée et lue en darija', () => {
  const r = afficher(contenu, { protocole: 'b', etape: 'y' }, 'darija')
  assert.equal(r.lignes[0].texte, 'da consigne')
  assert.equal(r.lignes[0].audio, '/audio/darija/x.mp3')
  assert.deepEqual(r.boutons, [{ valeur: 'fait', texte: 'da Fait' }])
  assert.equal(r.numeros_urgence[0].numero, '141')
})

test('boutons propres à l’étape, dans le même ordre que le serveur', () => {
  const etapes = { q: { ...etape('question', { aggravation: 'q', non: 'q', oui: 'q' }), boutons: { oui: t('Sorti'), aggravation: t('Évanoui') } } }
  const c = { ...contenu, protocoles: [{ ...contenu.protocoles[0], etapes }] }
  assert.deepEqual(afficher(c, { protocole: 'a', etape: 'q' }, 'fr').boutons.map((b) => b.texte), ['Sorti', 'Non', 'Évanoui'])
})

test('une étape retirée des fiches ramène à l’accueil', () => {
  assert.equal(afficher(contenu, { protocole: 'a', etape: 'ancienne' }, 'fr').etape, null)
})

test('l’accueil propose tous les scénarios', () => {
  assert.deepEqual(afficher(contenu, null, 'fr').boutons.map((b) => [b.groupe, b.valeur]), [['vital', 'b'], ['accident', 'a']])
  assert.equal(audiosDe(contenu, 'ar').length, 4)
  assert.equal(audiosDe(contenu, 'fr').length, 0)
})

test('étapes restantes par le chemin le plus court, même d’une fiche à l’autre', () => {
  assert.equal(restantes(contenu, { protocole: 'a', etape: 'q' }), 1)
  assert.equal(restantes(contenu, { protocole: 'b', etape: 'y' }), 1)
  assert.equal(restantes(contenu, { protocole: 'b', etape: 'z' }), 0)
})

test('nom d’une étiquette comprise', () => {
  assert.equal(nomEtiquette(contenu, 'a', 'darija'), 'da A')
  assert.equal(nomEtiquette(contenu, 'oui', 'fr'), 'Oui')
})

// Rejoue un volume toutes les 50 ms et donne l'instant et la raison de l'arrêt.
function ecouterVolumes(volumeA) {
  const suivre = detecteur()
  for (let ms = 0; ; ms += 50) {
    const etat = suivre(volumeA(ms), ms)
    if (etat === 'fini' || etat === 'rien') return [etat, ms]
  }
}

test('micro : s’arrête après la phrase, pas pendant une hésitation', () => {
  const phrase = (ms) => ((ms > 800 && ms < 2500) || (ms > 3500 && ms < 5000) ? 0.1 : 0.004)
  const [etat, ms] = ecouterVolumes(phrase)
  assert.equal(etat, 'fini')
  assert.ok(ms > 6400 && ms < 6800, `${ms}`)
})

test('micro : s’arrête aussi dans une rue bruyante', () => {
  const [etat, ms] = ecouterVolumes((ms) => (ms > 1000 && ms < 3000 ? 0.2 : 0.03))
  assert.equal(etat, 'fini')
  assert.ok(ms < 6000, `${ms}`)
})

test('micro : rien entendu, ou durée maximale', () => {
  assert.deepEqual(ecouterVolumes(() => 0.003), ['rien', 7000])
  const syllabes = (ms) => (ms % 400 < 300 ? 0.15 : 0.02)
  assert.deepEqual(ecouterVolumes(syllabes), ['fini', 15000])
})

test('micro : WAV mono 16 bits à 16 kHz', () => {
  const v = new DataView(encoderWav(new Float32Array([0, 1, -1, 2])))
  assert.equal(v.byteLength, 52)
  assert.equal(v.getUint32(24, true), 16000)
  assert.deepEqual([44, 46, 48, 50].map((i) => v.getInt16(i, true)), [0, 32767, -32767, 32767])
})
