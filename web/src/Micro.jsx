import { useEffect, useRef, useState } from 'react'
import { api } from './api.js'
import { ecouter, microPossible } from './dictee.js'
import { Carre, Micro as IconeMicro } from './icones.jsx'

// Une seule dictée à la fois. etat : repos, ouverture, ecoute, transcription.
// avis : ce qui n'a pas marché (clé de texte), effacé à l'essai suivant.
export function useDictee({ langue, avant, surTexte }) {
  const [etat, setEtat] = useState('repos')
  const [avis, setAvis] = useState(null)
  const volume = useRef(null) // élément animé
  const prise = useRef(null)
  const occupe = useRef(false)

  const demarrer = async () => {
    if (occupe.current) return
    occupe.current = true
    setAvis(null)
    setEtat('ouverture')
    avant() // la voix de l'application se tait
    try {
      prise.current = await ecouter((v) => volume.current?.style.setProperty('--volume', v.toFixed(2)))
      setEtat('ecoute')
      const wav = await prise.current.fini
      if (prise.current.annulee) return
      if (!wav) return setAvis('micro_rien')
      setEtat('transcription')
      const { texte } = await api.transcrire(wav, langue)
      if (!texte) return setAvis('micro_rien')
      setEtat('repos')
      await surTexte(texte)
    } catch (e) {
      setAvis(e.name === 'NotAllowedError' ? 'micro_refuse' : ['NotFoundError', 'NotReadableError'].includes(e.name) ? 'micro_absent' : 'micro_echec')
    } finally {
      prise.current = null
      occupe.current = false
      setEtat('repos')
    }
  }
  const annuler = () => {
    if (!prise.current) return
    prise.current.annulee = true
    prise.current.annuler()
  }
  useEffect(() => annuler, [])
  return { possible: microPossible(), etat, avis, volume, demarrer, arreter: () => prise.current?.arreter(), annuler }
}

// Grand bouton de l'accueil.
export function BoutonParler({ dictee, t, bloque }) {
  if (!dictee.possible || ['ecoute', 'transcription'].includes(dictee.etat)) return null
  return (
    <button className="parler" onClick={dictee.demarrer} disabled={bloque || dictee.etat !== 'repos'}>
      <span><IconeMicro taille={30} /></span>
      <strong>{t('parler')}</strong>
    </button>
  )
}

// Remplace la zone de saisie pendant que l'application écoute.
export function Ecoute({ dictee, t }) {
  const transcrit = dictee.etat === 'transcription'
  return (
    <div className="ecoute" ref={dictee.volume}>
      <p role="status">{t(transcrit ? 'micro_transcription' : 'micro_ecoute')}</p>
      {transcrit ? <span className="reflechit" aria-hidden="true"><i /><i /><i /></span> : (
        <>
          <button className="stop" onClick={dictee.arreter} aria-label={t('micro_fini')}><Carre taille={22} /></button>
          <button className="lien" onClick={dictee.annuler}>{t('annuler')}</button>
        </>
      )}
    </div>
  )
}
