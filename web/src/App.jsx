import { useCallback, useEffect, useRef, useState } from 'react'
import { Journal, Mode } from './Agent.jsx'
import { api } from './api.js'
import Bilan from './Bilan.jsx'
import { Accueil, Etape, Scenarios } from './Guide.jsx'
import { useDictee } from './Micro.jsx'
import { Epingle, Fiche, Marque, Telephone } from './icones.jsx'
import { afficher, audiosDe, avancer, scenarios } from './moteur.js'
import { lire } from './son.js'
import { LANGUES, texte } from './textes.js'

// Écrits ici aussi : les numéros s'affichent avant toute réponse du serveur.
const NUMEROS = [
  { numero: '141', nom: { fr: 'SAMU', ar: 'الإسعاف', darija: 'لابيلانس' } },
  { numero: '15', nom: { fr: 'Pompiers', ar: 'الوقاية المدنية', darija: 'البومبية' } },
  { numero: '112', nom: { fr: 'Mobile', ar: 'من الهاتف', darija: 'من التيليفون' } },
]

const memoire = {
  lire: (cle) => { try { return sessionStorage.getItem(cle) } catch { return null } },
  noter: (cle, v) => { try { sessionStorage.setItem(cle, v) } catch { /* navigation privée */ } },
  lireObjet: (cle) => { try { return JSON.parse(sessionStorage.getItem(cle)) } catch { return null } },
}

const positionDe = (vue) => vue.etape && { protocole: vue.protocole.id, etape: vue.etape.id }

function langueInitiale() {
  const choisie = memoire.lire('langue')
  if (choisie) return choisie
  return navigator.language?.startsWith('ar') ? 'darija' : 'fr'
}

export default function App() {
  const [langue, setLangue] = useState(langueInitiale)
  const [vue, setVue] = useState(null)
  const [contenu, setContenu] = useState(null)
  const [session, setSession] = useState(() => memoire.lire('session'))
  const [journal, setJournal] = useState([])
  const [attente, setAttente] = useState(false)
  const [avis, setAvis] = useState(null) // 'hors_ligne' | 'echec'
  const [ecran, setEcran] = useState('guide') // 'guide' | 'bilan' | 'choix' | 'journal'
  const [voix, setVoix] = useState(true)
  const [lecture, setLecture] = useState('repos') // 'en_cours' | 'lu' | 'bloque' | 'muet'
  const [relecture, setRelecture] = useState(0)
  const position = usePosition(session, langue)
  // Appuis faits sans réseau, rejoués par le serveur à la reconnexion.
  const file = useRef(memoire.lireObjet('file'))
  const chargement = useRef(null) // promesse des fiches
  const reprise = useRef(null)
  const occupe = useRef(false)
  const derniereCoupure = useRef(0)
  const voixEnCours = useRef(null)

  const envoyer = useCallback(async ({ vocal, ...action } = {}, lg = langue, neuf = false) => {
    if (occupe.current) return false
    occupe.current = true
    setAttente(true)
    // Après un rechargement de la page, l'étape affichée juste avant est encore en mémoire.
    const ici = neuf ? null : vue ? positionDe(vue) : memoire.lireObjet('etape')
    if (neuf) file.current = null
    // Ce que le témoin a dit et ce que l'assistant en a fait. Reste dans la page, jamais enregistré.
    const raconter = (r, horsLigne) => (action.message || action.bouton) && setJournal((j) => [...j, {
      id: j.length, message: action.message, vocal, bouton: action.bouton, horsLigne,
      touche: vue?.boutons.find((b) => b.valeur === action.bouton)?.texte,
      action: r.action, couche: r.comprehension?.couche, label: r.comprehension?.label, deja: r.comprehension?.deja ?? [],
      avant: ici?.protocole, apres: r.protocole?.id,
    }])
    try {
      if (Date.now() - derniereCoupure.current < 10000) throw new TypeError('réseau coupé')
      // Une reprise depuis l'accueil repart d'une session neuve.
      const neuve = neuf || (file.current && !file.current.depuis)
      const r = await api.chat({
        session_id: neuve ? undefined : session ?? undefined, langue: lg, ...action,
        hors_ligne: file.current ?? undefined,
      })
      file.current = null
      raconter(r)
      setVue(r)
      setSession(r.session_id)
      memoire.noter('session', r.session_id)
      setAvis(null)
      return true
    } catch (e) {
      // 429 (trop de requêtes) : on continue avec les fiches, comme sans réseau.
      if (e.statut >= 400 && e.statut < 500 && e.statut !== 429) {
        file.current = null // refusé : le renvoyer ne servirait à rien
        setAvis('echec')
        return false
      }
      derniereCoupure.current = Date.now()
      file.current ??= { depuis: ici, boutons: [] }
      const fiches = contenu ?? (await chargement.current)
      if (!fiches) {
        setAvis('echec')
        return false
      }
      setAvis('hors_ligne')
      if (action.bouton) {
        file.current.boutons.push(action.bouton)
        const suite = avancer(fiches, ici, action.bouton)
        const demarre = fiches.protocoles.some((p) => p.id === action.bouton)
        raconter({ action: demarre ? 'demarrer' : action.bouton === 'aggravation' ? 'basculer' : 'avancer', protocole: { id: suite?.protocole },
          comprehension: { couche: 'bouton', label: action.bouton } }, true)
        setVue(afficher(fiches, suite, lg))
      } else if (!action.message) {
        setVue(afficher(fiches, ici, lg))
      }
      return !action.message
    } finally {
      memoire.noter('file', JSON.stringify(file.current))
      occupe.current = false
      setAttente(false)
    }
  }, [vue, contenu, session, langue])

  const chargerFiches = () => {
    chargement.current = api.contenu().then((c) => { setContenu(c); return c }).catch(() => {
      clearTimeout(reprise.current)
      reprise.current = setTimeout(chargerFiches, 3000) // sans les fiches, pas de guidage hors réseau
      return null
    })
  }

  // Ouverture : fiches pour le mode sans réseau, puis écran d'accueil (ou étape en cours si la page est rechargée).
  useEffect(() => {
    chargerFiches()
    envoyer()
  }, [])
  useEffect(() => {
    if (vue) memoire.noter('etape', JSON.stringify(positionDe(vue)))
  }, [vue])

  // Retour du réseau : on s'en aperçoit sans attendre le prochain appui.
  useEffect(() => {
    if (!avis) return
    const t = setInterval(() => api.sante().then(() => {
      derniereCoupure.current = 0
      setAvis(null)
      if (!contenu) chargerFiches()
      if (!vue) envoyer()
    }).catch(() => {}), 5000)
    return () => clearInterval(t)
  }, [avis, vue, contenu, envoyer])

  useEffect(() => {
    document.documentElement.lang = langue === 'darija' ? 'ary' : langue
    document.documentElement.dir = langue === 'fr' ? 'ltr' : 'rtl'
    memoire.noter('langue', langue)
  }, [langue])
  useEffect(() => {
    if (contenu) navigator.serviceWorker?.ready.then((r) => r.active?.postMessage({ type: 'precharger', urls: audiosDe(contenu, langue) }))
  }, [contenu, langue])

  // Voix : une consigne affichée est lue aussitôt.
  useEffect(() => {
    if (!vue || !voix) return setLecture('repos')
    const arret = voixEnCours.current = new AbortController()
    setLecture('en_cours')
    lire(vue.lignes, arret.signal).then((r) => r !== 'interrompu' && setLecture(r))
    return () => arret.abort()
  }, [vue, voix, relecture])

  useEcranAllume()

  const choisirLangue = (lg) => {
    setLangue(lg)
    envoyer({}, lg)
  }
  const repondre = (action) => {
    setEcran('guide')
    return envoyer(action)
  }
  // Le micro : la voix de l'application se tait, et ce qui est entendu part comme un message écrit.
  const dictee = useDictee({
    langue,
    avant: () => { voixEnCours.current?.abort(); setLecture('repos') },
    surTexte: (message) => actuel.current({ message, vocal: true }),
  })
  const actuel = useRef(null) // la vue a pu changer pendant la dictée
  actuel.current = repondre
  const recommencer = async () => {
    dictee.annuler()
    setEcran('guide')
    if (await envoyer({}, langue, true)) setJournal([])
  }

  const t = (cle, valeurs) => texte(cle, langue, valeurs)
  const enGuidage = Boolean(vue?.etape)
  const choisir = (valeur) => repondre({ bouton: valeur })
  const retour = () => setEcran('guide')
  const bilan = <Bilan session={session} langue={langue} position={position} vue={vue} t={t} fermer={retour} />
  return (
    <div className={`appli ecran-${ecran}`} data-scenario={vue?.protocole?.id}>
      <header>
        <button className="marque" onClick={recommencer} aria-label={t('nouvelle')} title={t('nouvelle')}>
          <Marque /><span>{t('nom')}</span>
        </button>
        <div className="langues" dir="ltr" role="group" aria-label="Langue / اللغة">
          {LANGUES.map((l) => (
            <button key={l.id} aria-pressed={l.id === langue} onClick={() => choisirLangue(l.id)}>{l.nom}</button>
          ))}
        </div>
        <nav className="appels" aria-label={t('appeler')}>
          {NUMEROS.map((n) => (
            <a key={n.numero} href={`tel:${n.numero}`} aria-label={`${t('appeler')} ${n.numero} ${n.nom[langue]}`}>
              <Telephone taille={18} />
              <strong dir="ltr">{n.numero}</strong>
              <span>{n.nom[langue]}</span>
            </a>
          ))}
        </nav>
      </header>

      {avis && <p className="avis" role="alert">{t(avis)}</p>}

      <div className="corps">
        <section className="principal">
          <Lieu position={position} t={t} ouvrir={() => setEcran('bilan')} />
          {ecran === 'choix' ? (
            <main className="defile choix">
              <h1>{t('choisir')}</h1>
              <Scenarios t={t} liste={scenarios(contenu, langue)} choisir={choisir} />
              <button className="secondaire" onClick={retour}>{t('fermer')}</button>
            </main>
          ) : vue && (enGuidage ? (
            <Etape vue={vue} contenu={contenu} t={t} attente={attente} voix={voix} lecture={lecture} journal={journal} langue={langue}
              repondre={repondre} dictee={dictee}
              reecouter={() => { setVoix(true); setRelecture((n) => n + 1) }}
              basculerVoix={() => setVoix((v) => !v)}
              changer={contenu ? () => setEcran('choix') : null}
              ouvrirJournal={() => setEcran('journal')} ouvrirBilan={() => setEcran('bilan')} />
          ) : (
            <Accueil vue={vue} t={t} attente={attente} langue={langue} repondre={repondre} journal={journal} dictee={dictee} />
          ))}
        </section>

        <aside className="cote">
          {enGuidage || journal.length > 0
            ? <><Journal entrees={journal} contenu={contenu} langue={langue} t={t} fermer={retour} />{bilan}</>
            : <><Mode t={t} />{ecran === 'bilan' && bilan}</>}
        </aside>
      </div>
    </div>
  )
}

function Lieu({ position, t, ouvrir }) {
  const { etat, repere, lat, lon, reessayer } = position
  return (
    <div className="lieu">
      <Epingle taille={20} />
      {etat === 'ok' ? (
        <p><span>{t('pres_de')}</span> <Adresse texte={repere ?? `${lat.toFixed(5)}, ${lon.toFixed(5)}`} /></p>
      ) : (
        <p>
          {t(etat === 'recherche' ? 'position_recherche' : 'position_refusee')}{' '}
          {etat === 'refusee' && <button className="lien" onClick={reessayer}>{t('reessayer')}</button>}
        </p>
      )}
      <button className="quoi-dire" onClick={ouvrir}><Fiche taille={18} />{t('quoi_dire')}</button>
    </div>
  )
}

// Le repère et la ville ; l'adresse complète est dans le résumé pour les secours.
function Adresse({ texte: adresse }) {
  const [repere, ...suite] = adresse.replace(/[\u2068\u2069]/g, '').split(/[،,] /)
  return <strong dir="auto">{repere}{suite.length > 0 && <small>, <bdi>{suite.at(-1)}</bdi></small>}</strong>
}

function usePosition(session, langue) {
  const [gps, setGps] = useState({ etat: 'recherche' })
  const [repere, setRepere] = useState(null)
  const chercher = useCallback(() => {
    if (!navigator.geolocation) return setGps({ etat: 'refusee' })
    setGps({ etat: 'recherche' })
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => setGps({ etat: 'ok', lat: coords.latitude, lon: coords.longitude, precision: coords.accuracy }),
      () => setGps({ etat: 'refusee' }),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 30000 },
    )
  }, [])
  useEffect(chercher, [chercher])
  useEffect(() => {
    if (gps.etat !== 'ok' || !session) return
    let annule = false
    api.position(session, { lat: gps.lat, lon: gps.lon, precision_m: gps.precision, langue })
      .then((r) => !annule && setRepere(r.repere)).catch(() => {})
    return () => { annule = true }
  }, [gps, session, langue])
  return { ...gps, repere, reessayer: chercher }
}

function useEcranAllume() {
  useEffect(() => {
    let verrou = null
    const demander = async () => {
      if (document.visibilityState !== 'visible' || (verrou && !verrou.released)) return
      verrou = (await navigator.wakeLock?.request('screen').catch(() => null)) ?? null
    }
    demander()
    document.addEventListener('visibilitychange', demander)
    document.addEventListener('pointerdown', demander)
    return () => {
      document.removeEventListener('visibilitychange', demander)
      document.removeEventListener('pointerdown', demander)
      verrou?.release()
    }
  }, [])
}
