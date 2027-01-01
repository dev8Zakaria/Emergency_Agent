import { useCallback, useEffect, useState } from 'react'
import { api } from './api.js'
import { Partage } from './icones.jsx'
import { texte } from './textes.js'

// Résumé à lire au régulateur du 141 ou du 15.
export default function Bilan({ session, langue, position, vue, t, fermer }) {
  const [lg, setLg] = useState(langue)
  useEffect(() => setLg(langue), [langue])
  const [bilan, setBilan] = useState(null)
  const [echec, setEchec] = useState(false)
  const charger = useCallback(() => {
    if (!session) return setEchec(true)
    api.bilan(session, lg).then((b) => { setBilan(b); setEchec(false) }).catch(() => setEchec(true))
  }, [session, lg])
  useEffect(() => {
    charger()
    const minuteur = setInterval(charger, 30000)
    return () => clearInterval(minuteur)
  }, [charger, position.repere, vue])

  const choisirAge = async (age) => {
    await api.age(session, age).catch(() => {})
    charger()
  }
  const partager = async () => {
    const carte = position.etat === 'ok' ? `\nhttps://maps.google.com/?q=${position.lat},${position.lon}` : ''
    const message = bilan.texte + carte
    if (navigator.share) return navigator.share({ text: message }).catch(() => {})
    window.open(`https://wa.me/?text=${encodeURIComponent(message)}`, '_blank', 'noopener')
  }
  const autre = lg === 'fr' ? (langue === 'fr' ? 'ar' : langue) : 'fr'
  return (
    <section className="bilan carte" lang={lg === 'darija' ? 'ary' : lg} dir={lg === 'fr' ? 'ltr' : 'rtl'}>
      <div className="carte-tete">
        <h2>{texte('resume', lg)}</h2>
        {bilan && <button className="lien" onClick={() => setLg(autre)} lang={autre === 'fr' ? 'fr' : 'ar'}>{texte('langue_bilan', autre)}</button>}
      </div>
      <p className="aide">{texte('lire_bilan', lg)}</p>
      {echec && !bilan && <p>{t('bilan_hors_ligne')}</p>}
      {bilan && (
        <dl>
          {bilan.lignes.map((l) => (
            <div key={l.champ} className={l.connu ? '' : 'inconnu'}>
              <dt>{l.libelle}</dt>
              {l.valeurs.map((v) => <dd key={v}>{v}</dd>)}
              {l.champ === 'age' && !bilan.age && (
                <dd className="ages">
                  {bilan.ages.map((a) => <button key={a.valeur} onClick={() => choisirAge(a.valeur)}>{a.texte}</button>)}
                </dd>
              )}
            </div>
          ))}
        </dl>
      )}
      {bilan && <button className="secondaire partager" onClick={partager}><Partage taille={18} />{t('partager')}</button>}
      <button className="secondaire fermer" onClick={fermer}>{t('fermer')}</button>
    </section>
  )
}
