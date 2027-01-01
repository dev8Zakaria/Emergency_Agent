const Icone = ({ children, taille = 22, plein }) => (
  <svg viewBox="0 0 24 24" width={taille} height={taille} fill={plein ? 'currentColor' : 'none'} stroke={plein ? 'none' : 'currentColor'}
    strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{children}</svg>
)

export const Telephone = (p) => <Icone plein {...p}><path d="M6.6 3h2.6c.6 0 1.1.4 1.2 1l.7 3.3c.1.5-.1.9-.4 1.2L8.6 10a12.6 12.6 0 0 0 5.4 5.4l1.5-2.1c.3-.3.7-.5 1.2-.4l3.3.7c.6.1 1 .6 1 1.2v2.6c0 2-1.6 3.5-3.5 3.4C10 20.3 3.7 14 3.2 6.5 3.1 4.6 4.6 3 6.6 3Z" /></Icone>
export const Epingle = (p) => <Icone {...p}><path d="M12 21s7-6.2 7-11.5a7 7 0 0 0-14 0C5 14.8 12 21 12 21Z" /><circle cx="12" cy="9.5" r="2.5" /></Icone>
export const Fiche = (p) => <Icone {...p}><path d="M9 4.5H6.5A1.5 1.5 0 0 0 5 6v13.5A1.5 1.5 0 0 0 6.5 21h11a1.5 1.5 0 0 0 1.5-1.5V6a1.5 1.5 0 0 0-1.5-1.5H15M9 3h6v3.5H9zM8.5 11.5h7M8.5 15.5h4.5" /></Icone>
export const Son = (p) => <Icone {...p}><path d="M4 9.5v5h3.5l4.5 4v-13l-4.5 4zM16 9a4.5 4.5 0 0 1 0 6M18.8 6.5a8.5 8.5 0 0 1 0 11" /></Icone>
export const Lecture = (p) => <Icone plein {...p}><path d="M7 4.8v14.4c0 .9 1 1.4 1.7.9l10.6-7.2c.7-.4.7-1.4 0-1.8L8.7 3.9C8 3.4 7 3.9 7 4.8Z" /></Icone>
export const Muet = (p) => <Icone {...p}><path d="M4 9.5v5h3.5l4.5 4v-13l-4.5 4zM16.5 9.5l5 5M21.5 9.5l-5 5" /></Icone>
export const Micro = (p) => <Icone {...p}><rect x="9" y="3" width="6" height="11.5" rx="3" /><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3" /></Icone>
export const Carre = (p) => <Icone plein {...p}><rect x="5" y="5" width="14" height="14" rx="3" /></Icone>
export const Envoi = (p) => <Icone {...p}><path d="M4 12h15M13 5.5l6.5 6.5-6.5 6.5" /></Icone>
export const Coche = (p) => <Icone {...p}><path d="M5 12.5l4.5 4.5L19 7.5" /></Icone>
export const Bascule = (p) => <Icone {...p}><path d="M4 8h12M12.5 4.5L16 8l-3.5 3.5M20 16H8M11.5 12.5L8 16l3.5 3.5" /></Icone>
export const Question = (p) => <Icone {...p}><path d="M9 9.2a3 3 0 1 1 4.5 2.6c-1 .6-1.5 1.2-1.5 2.2M12 17.5v.1" /></Icone>
export const Partage = (p) => <Icone {...p}><path d="M12 15V4M8 7.5l4-4 4 4M5 12.5v6A1.5 1.5 0 0 0 6.5 20h11a1.5 1.5 0 0 0 1.5-1.5v-6" /></Icone>

export const Marque = ({ taille = 30 }) => (
  <svg viewBox="0 0 32 32" width={taille} height={taille} aria-hidden="true">
    <rect width="32" height="32" rx="10" fill="var(--theme)" />
    <path d="M6 17h4.5l2.5-6.5 4.5 12 3-8 1.5 2.5h4" fill="none" stroke="#fff" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
)
