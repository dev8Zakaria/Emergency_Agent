import { useEffect, useRef, useState } from 'react'
import { decision, dejaSu } from './Agent.jsx'
import { Envoi, Lecture, Micro, Muet, Son, Telephone } from './icones.jsx'
import { BoutonParler, Ecoute } from './Micro.jsx'
import { restantes } from './moteur.js'
import { Pictogramme, PictogrammeScenario } from './pictogrammes.jsx'
import { demarrerRythme } from './son.js'
import { EXEMPLES } from './textes.js'

export function Accueil({ vue, t, attente, langue, repondre, journal, dictee }) {
  // La question (dernière phrase) en titre, la consigne d'appel au-dessus.
  const phrases = vue.lignes.at(-1).texte.split(/(?<=[.؟?]) /)
  const question = phrases.pop()
  const dernier = journal.at(-1)
  const perdu = dernier?.action === 'clarifier'
  return (
    <main className="defile accueil">
      {!perdu && phrases.length > 0 && <p className="appel-dabord"><Texte>{phrases.join(' ')}</Texte></p>}
      <h1 aria-live="assertive"><Texte>{perdu ? vue.lignes.at(-1).texte : question}</Texte></h1>
      {perdu && dernier.vocal && <p className="entendu">{t('entendu')} : <q dir="auto">{dernier.message}</q></p>}
      <BoutonParler dictee={dictee} t={t} bloque={attente} />
      <Message dictee={dictee} grand t={t} indication={t(dictee.possible ? 'ou_ecrire' : 'ecrire')} bloque={attente} envoyer={(message) => repondre({ message })} />
      {attente ? <p className="reflechit" role="status"><i /><i /><i /> {t('attente')}</p> : (
        <div className="exemples">
          <span>{t('exemple')}</span>
          {EXEMPLES[langue].map((e) => <button key={e} onClick={() => repondre({ message: e })}>{e}</button>)}
        </div>
      )}
      <h2>{t('ou_choisir')}</h2>
      <Scenarios t={t} liste={vue.boutons} choisir={(valeur) => repondre({ bouton: valeur })} bloque={attente} />
      <Mentions t={t} brouillon micro={dictee.possible} />
    </main>
  )
}

export function Etape({ vue, contenu, t, attente, voix, lecture, journal, langue, repondre, dictee, reecouter, basculerVoix, changer, ouvrirJournal, ouvrirBilan }) {
  const { etape, protocole, boutons, lignes } = vue
  const listeScenarios = etape.type === 'fin' && boutons.length > 1
  // Étapes vues depuis l'ouverture de cette fiche, celle-ci comprise.
  const depuis = journal.findLastIndex((e) => ['demarrer', 'basculer'].includes(e.action))
  const faites = Math.max(1, journal.slice(Math.max(0, depuis)).filter((e) => e.action !== 'clarifier').length)
  const reste = contenu ? restantes(contenu, { protocole: protocole.id, etape: etape.id }) : 0
  const total = etape.type === 'fin' ? faites : faites + reste
  const derniere = journal.at(-1)
  // Le changement de fiche est déjà annoncé, en plus complet, par le bandeau de l'assistant.
  const affichees = derniere?.action === 'basculer' ? lignes.slice(-1) : lignes
  return (
    <main className="etape">
      <div className="defile" key={`${protocole.id}:${etape.id}`}>
        <div className="fil">
          <span className="vignette"><PictogrammeScenario id={protocole.id} /></span>
          <strong>{protocole.titre}</strong>
          <span className="barre" role="progressbar" aria-valuenow={faites} aria-valuemin="0" aria-valuemax={total} aria-label={t('avancement')}>
            {Array.from({ length: total }, (_, i) => <i key={i} className={i < faites ? 'faite' : ''} />)}
          </span>
          <div className="voix">
            <button className={`ecouter ${lecture}`} onClick={reecouter} aria-label={t('ecouter')} title={t('ecouter')}>
              {lecture === 'en_cours' ? <span className="onde" aria-hidden="true"><i /><i /><i /><i /></span> : <Lecture taille={18} />}
              <span>{t('ecouter')}</span>
            </button>
            <button className="rond" onClick={basculerVoix} aria-label={t(voix ? 'couper_son' : 'remettre_son')} title={t(voix ? 'couper_son' : 'remettre_son')}>
              {voix ? <Son taille={20} /> : <Muet taille={20} />}
            </button>
          </div>
        </div>
        {derniere && (derniere.message || derniere.action === 'basculer') && (
          <button className={`decision ${derniere.action}`} onClick={ouvrirJournal}>
            {derniere.vocal && <q dir="auto">{derniere.message}</q>}
            {decision(derniere, contenu, langue, t)}
            {derniere.deja.length > 0 && <small>{dejaSu(derniere, t)}</small>}
          </button>
        )}
        <div className={`scene ${affichees.at(-1).texte.length > 115 ? 'longue' : ''}`}>
          <div className="dessin">
            <Pictogramme nom={etape.pictogramme} />
            {etape.metronome && <Rythme parMinute={etape.metronome} pret={lecture !== 'en_cours'} muet={dictee.etat !== 'repos'} t={t} />}
          </div>
          <div className="texte">
            <div className="consigne" aria-live="assertive">
              {affichees.map((l, i) => (
                <p key={i} className={i < affichees.length - 1 ? 'annonce' : ''}><Texte>{l.texte}</Texte></p>
              ))}
            </div>
            {lecture === 'muet' && <p className="aide">{t('muet')}</p>}
          </div>
        </div>
        {listeScenarios && <Scenarios t={t} liste={boutons} choisir={(valeur) => repondre({ bouton: valeur })} bloque={attente} />}
        <Mentions t={t} protocole={protocole} brouillon={protocole.statut === 'brouillon'} />
      </div>
      <div className="reponses">
        {etape.telephone && (
          <a className="antipoison" href={`tel:${etape.telephone}`}><Telephone taille={20} /><span>{t('antipoison')}</span><strong dir="ltr">{etape.telephone.replace(/^(\d{4})(\d{3})(\d{3})$/, '$1 $2 $3')}</strong></a>
        )}
        {attente && <p className="reflechit" role="status"><i /><i /><i /> {t('attente')}</p>}
        {!listeScenarios && boutons.length > 0 && (
          <div className="boutons">
            {boutons.map((b) => (
              <button key={b.valeur} className={b.valeur} disabled={attente} onClick={() => repondre({ bouton: b.valeur })}>{b.texte}</button>
            ))}
          </div>
        )}
        {etape.type === 'fin' && <button className="secondaire ouvrir-bilan" onClick={ouvrirBilan}>{t('quoi_dire')}</button>}
        <Message dictee={dictee} t={t} indication={t(etape.type === 'fin' ? 'ecrire' : 'repondre')} bloque={attente} envoyer={(message) => repondre({ message })} />
        <p className="liens">
          {changer && <button className="lien" onClick={changer}>{t('changer')}</button>}
          {journal.length > 0 && <button className="lien vers-journal" onClick={ouvrirJournal}>{t('journal')}</button>}
        </p>
      </div>
    </main>
  )
}

// Les nombres (« 5 à 6 », « 141 ») gardent leur sens de lecture dans un texte arabe ;
// en français, « ? » et « : » ne passent jamais seuls à la ligne.
function Texte({ children }) {
  return children.replace(/ ([?!:;»])/g, '\u00a0$1').replace(/« /g, '«\u00a0').split(/(\d+)/).map((m, i) => (i % 2 ? <bdi key={i}>{m}</bdi> : m))
}

export function Scenarios({ liste, choisir, bloque, t }) {
  const groupes = [...new Set(liste.map((s) => s.groupe))]
  return groupes.map((g) => (
    <section key={g} className="famille">
      <h3>{t(`groupe_${g}`)}</h3>
      <div className="scenarios">
        {liste.filter((s) => s.groupe === g).map((s) => (
          <button key={s.valeur} data-scenario={s.valeur} disabled={bloque} onClick={() => choisir(s.valeur)}>
            <span className="vignette"><PictogrammeScenario id={s.valeur} /></span>
            <span>{s.texte}</span>
          </button>
        ))}
      </div>
    </section>
  ))
}

// Comme dans une messagerie : le micro quand la zone est vide, la flèche dès qu'on écrit.
function Message({ indication, envoyer, bloque, dictee, grand, t }) {
  const [message, setMessage] = useState('')
  const soumettre = async (e) => {
    e.preventDefault()
    const m = message.trim()
    if (m && (await envoyer(m))) setMessage('')
  }
  if (['ecoute', 'transcription'].includes(dictee.etat)) return <Ecoute dictee={dictee} t={t} />
  const parler = dictee.possible && !grand && !message
  return (
    <>
    <form className="message" onSubmit={soumettre}>
      <input value={message} onChange={(e) => setMessage(e.target.value)} placeholder={indication} aria-label={indication}
        maxLength={500} dir="auto" autoComplete="off" enterKeyHint="send" />
      {parler
        ? <button type="button" disabled={bloque || dictee.etat !== 'repos'} onClick={dictee.demarrer} aria-label={t('parler_court')} title={t('parler_court')}><Micro /></button>
        : <button className="envoi" disabled={bloque || !message.trim()} aria-label={t('envoyer')} title={t('envoyer')}><Envoi /></button>}
    </form>
    {dictee.avis && <p className="avis-micro" role="alert">{t(dictee.avis)}</p>}
    </>
  )
}

function Mentions({ t, protocole, brouillon, micro }) {
  return (
    <footer className="mentions">
      {brouillon && <p><strong>{t('brouillon')}</strong></p>}
      <p>{t('complement')}</p>
      {micro && <p>{t('micro_google')}</p>}
      <p>
        {protocole && <>{t('source')} : <bdi>{protocole.sources.map((s) => s.nom).join(' ; ')}</bdi> · </>}
        {t('carte')} : <bdi dir="ltr">© OpenStreetMap</bdi>
      </p>
    </footer>
  )
}

function Rythme({ parMinute, pret, muet, t }) {
  // Les deux mains sont prises : le rythme part seul, en sourdine tant que la voix parle.
  const [actif, setActif] = useState(true)
  const rond = useRef(null)
  const volume = useRef(0.1)
  volume.current = muet ? 0.0001 : pret ? 0.6 : 0.1
  useEffect(() => {
    if (!actif) return
    return demarrerRythme(parMinute, () => {
      rond.current?.animate([{ transform: 'scale(1.18)' }, { transform: 'scale(1)' }], { duration: 250, easing: 'ease-out' })
    }, () => volume.current)
  }, [actif, parMinute])
  return (
    <div className="rythme">
      <span className="battement" ref={rond} dir="ltr">{parMinute}<small>/min</small></span>
      <p>{t('rythme')}</p>
      <button className="lien" onClick={() => setActif((a) => !a)}>{t(actif ? 'arreter_rythme' : 'lancer_rythme')}</button>
    </div>
  )
}
