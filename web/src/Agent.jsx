import { Bascule, Coche, Envoi, Question } from './icones.jsx'
import { nomEtiquette } from './moteur.js'

const ICONES = { demarrer: Coche, avancer: Envoi, basculer: Bascule, clarifier: Question }

// Une phrase simple par décision du graphe (voir api/app/agent.py).
export function decision(e, contenu, langue, t) {
  const titre = (id) => (contenu && id && nomEtiquette(contenu, id, langue)) || ''
  if (e.action === 'basculer' && e.apres === e.avant) return t('decision_aggraver')
  if (e.action === 'basculer') return t('decision_basculer', { avant: titre(e.avant), apres: titre(e.apres) })
  if (e.action === 'demarrer') return t('decision_demarrer', { apres: titre(e.apres) })
  if (e.action === 'avancer') {
    return e.apres !== e.avant ? t('decision_changer', { apres: titre(e.apres) }) : t('decision_avancer')
  }
  return t('decision_clarifier')
}

// Ce que l'assistant n'a pas redemandé, et pourquoi.
export const dejaSu = (e, t) => e.deja.map((d) => t(`deja_${d}`)).join(' ')

export function Journal({ entrees, contenu, langue, t, fermer }) {
  // « C'est fait » n'apprend rien : seuls les phrases et les vrais choix sont racontés.
  const utiles = entrees.filter((e) => e.message || e.bouton !== 'fait')
  const nom = (label) => (contenu && nomEtiquette(contenu, label, langue)) || label
  return (
    <section className="journal carte">
      <div className="carte-tete"><h2>{t('journal')}</h2></div>
      <p className="aide">{t('journal_aide')}</p>
      <ol>
        {utiles.map((e) => {
          const Icone = ICONES[e.action] ?? Question
          return (
            <li key={e.id} className={`${e.action} ${e.message ? 'phrase' : 'touche'}`}>
              <p className="dit" dir="auto">{e.message ?? e.touche ?? nom(e.bouton)}</p>
              <div className="pense">
                <span className="puce"><Icone taille={16} /></span>
                <div>
                  {e.message && e.label && (
                    <p className="compris">{t('compris')} <strong>{nom(e.label)}</strong> <small>{t(`couche_${e.couche}`)}</small></p>
                  )}
                  <p>{decision(e, contenu, langue, t)}{e.horsLigne && <small> {t('sans_reseau')}</small>}</p>
                  {e.deja.length > 0 && <p className="deja">{dejaSu(e, t)}</p>}
                </div>
              </div>
            </li>
          )
        }).reverse()}
      </ol>
      <button className="secondaire fermer" onClick={fermer}>{t('fermer')}</button>
    </section>
  )
}

// Accueil sur grand écran : ce que fait l'application, en trois phrases.
export function Mode({ t }) {
  return (
    <section className="mode carte">
      <div className="carte-tete"><h2>{t('mode')}</h2></div>
      <ol>
        {[1, 2, 3].map((n) => (
          <li key={n}><strong>{t(`mode_${n}`)}</strong><p>{t(`mode_${n}_texte`)}</p></li>
        ))}
      </ol>
    </section>
  )
}
