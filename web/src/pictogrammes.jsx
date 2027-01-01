// Pictogrammes dans l'esprit des panneaux de secours ISO 7010, sans texte. --fond : couleur derrière le dessin.
// Le nom est celui du champ « pictogramme » des fiches. Cadre : 120 × 90.

const Tete = ({ x, y, r = 8 }) => <circle cx={x} cy={y} r={r} fill="currentColor" stroke="none" />
const Trait = ({ d, l = 8 }) => <path d={d} strokeWidth={l} />
const Fin = ({ d }) => <path d={d} strokeWidth={4} />
const Fleche = ({ x, y, angle = 0, long = 16 }) => (
  <g transform={`translate(${x} ${y}) rotate(${angle})`} strokeWidth={5}>
    <path d={`M0 0V${long}M-6 ${long - 6}L0 ${long}L6 ${long - 6}`} />
  </g>
)
const Couche = () => (
  <>
    <Tete x={16} y={70} />
    <Trait d="M30 72H64" l={12} />
    <Trait d="M66 73H108" l={9} />
  </>
)
const Goutte = ({ x, y, e = 1 }) => (
  <path
    transform={`translate(${x} ${y}) scale(${e})`}
    d="M0 -14C6 -5 9 0 9 5A9 9 0 0 1 -9 5C-9 0 -6 -5 0 -14Z"
    fill="currentColor"
    stroke="none"
  />
)
const Flamme = ({ x, y, e = 1 }) => (
  <path
    transform={`translate(${x} ${y}) scale(${e})`}
    d="M2 -30C6 -18 20 -12 20 6A20 20 0 0 1 -20 6C-20 -4 -13 -9 -11 -18C-6 -14 -4 -10 -4 -6C2 -12 3 -20 2 -30Z"
    fill="currentColor"
    stroke="none"
  />
)
const Main = () => (
  <>
    <path d="M44 50Q44 44 50 44H74Q80 44 80 50V66Q80 82 62 82Q44 82 44 66Z" fill="currentColor" stroke="none" />
    <Trait d="M48 48V24M57.5 46V16M67 46V18M76 48V26" l={7} />
    <Trait d="M47 68L32 54" l={8} />
  </>
)

const Vagues = ({ x }) => <Fin d={`M${x} 72Q${x - 7} 62 ${x} 52T${x} 32T${x} 12`} />
// Bébé sur le dos, deux pouces au milieu de la poitrine.
const BebeSurLeDos = () => (
  <>
    <circle cx={24} cy={60} r={13} fill="currentColor" stroke="none" />
    <Trait d="M46 62H78" l={18} />
    <Trait d="M88 60L104 52M88 66L106 66" l={7} />
    <g className="presse"><Trait d="M38 8L55 30V42M84 8L67 30V42" l={7} /></g>
  </>
)

const DESSINS = {
  parler: (
    <>
      <Couche />
      <Tete x={68} y={20} />
      <Trait d="M72 34L86 56" l={11} />
      <Trait d="M73 36L42 60" l={6} />
      <Trait d="M86 58L72 62" />
      <Fin d="M54 14Q48 20 54 27M45 9Q36 20 45 32" />
    </>
  ),
  rester: (
    <>
      <Couche />
      <Tete x={56} y={24} />
      <Trait d="M58 38L64 58" l={11} />
      <Trait d="M58 40L36 62" l={6} />
      <Trait d="M66 58H84" />
      <path d="M92 34C86 26 78 31 82 39L92 49L102 39C106 31 98 26 92 34Z" fill="currentColor" stroke="none" />
    </>
  ),
  tete: (
    <>
      <circle cx={44} cy={52} r={17} fill="currentColor" stroke="none" />
      <path d="M56 38L68 46L60 56Z" fill="currentColor" stroke="none" />
      <Trait d="M72 68H112" l={18} />
      <Fin d="M76 34A34 34 0 0 0 24 24M26 12L23 25L36 27" />
      <Trait d="M8 80H112" l={4} />
    </>
  ),
  respiration: (
    <>
      <Couche />
      <Fin d="M12 52Q6 45 12 38T12 24M23 52Q17 45 23 38T23 24" />
      <g className="souffle">
        <path d="M40 54Q52 44 64 54" strokeWidth={4} />
        <Fleche x={52} y={40} angle={180} long={14} />
      </g>
      <circle cx={92} cy={32} r={16} strokeWidth={5} />
      <Fin d="M92 22V32L99 37M88 10H96" />
    </>
  ),
  appel: (
    <>
      <rect x={40} y={8} width={40} height={74} rx={7} strokeWidth={6} />
      <path d="M52 34C52 50 60 58 72 60L74 52L67 49L63 52C60 50 59 47 58 44L61 40L58 33Z" fill="currentColor" stroke="none" />
      <g className="ondes"><Fin d="M92 32Q98 45 92 58M102 24Q112 45 102 66M28 32Q22 45 28 58M18 24Q8 45 18 66" /></g>
    </>
  ),
  compressions: (
    <>
      <Couche />
      <g className="presse">
        <Tete x={50} y={12} />
        <Trait d="M55 26L80 45" l={11} />
        <Trait d="M53 28L48 60" l={7} />
      </g>
      <Trait d="M80 48L78 62" />
      <Fleche x={28} y={34} long={22} />
    </>
  ),
  visage: (
    <>
      <circle cx={60} cy={45} r={34} strokeWidth={6} />
      <circle cx={47} cy={37} r={4.5} fill="currentColor" stroke="none" />
      <Trait d="M68 42L78 45" l={5} />
      <Trait d="M43 57Q54 64 62 60Q70 57 74 68" l={5} />
      <Fleche x={106} y={34} long={24} />
    </>
  ),
  bras: (
    <>
      <Tete x={60} y={15} r={9} />
      <Trait d="M60 32V58" l={16} />
      <Trait d="M54 60V84M66 60V84" l={8} />
      <Trait d="M54 32H22" l={7} />
      <Trait d="M66 32L80 56" l={7} />
      <Fleche x={100} y={30} long={26} />
    </>
  ),
  eloigner: (
    <>
      <Flamme x={26} y={58} />
      <Tete x={84} y={15} />
      <Trait d="M82 30L76 52" l={11} />
      <Trait d="M76 54L88 66L84 82M74 54L62 68L52 74" l={7} />
      <Trait d="M82 32L98 44" l={6} />
      <Fin d="M98 66H114M108 59L115 66L108 73" />
    </>
  ),
  eau: (
    <>
      <Trait d="M14 18H54Q66 18 66 32" l={10} />
      <Trait d="M32 8V16M22 6H42" l={6} />
      <g className="goutte"><Goutte x={58} y={52} e={0.6} /></g>
      <g className="goutte tard"><Goutte x={74} y={52} e={0.6} /></g>
      <Trait d="M26 74H84" l={13} />
      <Trait d="M86 70L104 66M86 75H108M86 79L102 84" l={5} />
    </>
  ),
  bijoux: (
    <>
      <g transform="translate(-14 0)">
        <Main />
      </g>
      <circle cx={94} cy={34} r={11} strokeWidth={6} />
      <path d="M88 18L94 11L100 18Z" fill="currentColor" stroke="none" />
      <Fin d="M74 60H108M101 53L108 60L101 67" />
    </>
  ),
  main: <Main />,
  pansement: (
    <>
      <g transform="rotate(-24 60 45)">
        <rect x={14} y={30} width={92} height={30} rx={15} fill="currentColor" stroke="none" />
        <path d="M60 37V53M52 45H68" stroke="var(--fond)" strokeWidth={6} />
      </g>
    </>
  ),
  gorge: (
    <>
      <Tete x={60} y={22} r={14} />
      <path d="M34 84V66Q34 52 48 50H72Q86 52 86 66V84Z" fill="currentColor" stroke="none" />
      <Trait d="M22 80L24 58L50 44M98 80L96 58L70 44" l={9} />
      <path d="M50 44H70" stroke="var(--fond)" strokeWidth={3} />
    </>
  ),
  tousser: (
    <>
      <circle cx={42} cy={36} r={20} fill="currentColor" stroke="none" />
      <path d="M58 28L70 38L60 42Z" fill="currentColor" stroke="none" />
      <path d="M20 86Q20 62 42 62Q62 62 64 86Z" fill="currentColor" stroke="none" />
      <Fin d="M78 40L94 30M80 48H100M78 56L94 66" />
    </>
  ),
  claques: (
    <>
      <Tete x={26} y={42} />
      <Trait d="M38 44L66 48" l={12} />
      <Trait d="M68 50V82M60 50V82" l={7} />
      <Trait d="M36 48L32 68" l={6} />
      <Tete x={92} y={14} />
      <Trait d="M92 28V54" l={11} />
      <Trait d="M96 56V82M88 56V82" l={7} />
      <g className="frappe"><Trait d="M90 30L70 22L56 34" l={6} /></g>
      <Fin d="M44 30L38 22M52 25L50 15" />
    </>
  ),
  heimlich: (
    <>
      <Tete x={48} y={16} />
      <Tete x={76} y={12} />
      <Trait d="M50 32V54" l={14} />
      <Trait d="M76 28V54" l={13} />
      <Trait d="M46 56L42 82M56 56V82M74 56V82M82 56L86 82" l={7} />
      <path d="M78 34L60 48H40" stroke="var(--fond)" strokeWidth={10} />
      <Trait d="M78 34L60 48H42" l={5} />
      <Fin d="M14 54L30 42M18 41L31 41L29 54" />
    </>
  ),
  comprimer: (
    <>
      <Trait d="M8 70H112" l={17} />
      <rect x={42} y={50} width={36} height={11} rx={3} fill="currentColor" stroke="none" />
      <Trait d="M60 42L92 12" l={11} />
      <Trait d="M46 44H74" l={9} />
      <Fleche x={28} y={18} long={26} />
    </>
  ),
  evanoui: (
    <>
      <Couche />
      <path d="M44 34c0-5 8-5 8 1 0 8-14 8-14-1 0-13 22-13 22 1 0 15-30 16-30-1" strokeWidth={4} transform="translate(-14 12)" />
    </>
  ),
  allonger: (
    <>
      <Couche />
      <Fleche x={52} y={26} long={26} />
      <Trait d="M6 86H114" l={4} />
    </>
  ),
  sang: (
    <>
      <g className="goutte"><Goutte x={52} y={42} e={2.4} /></g>
      <g className="goutte tard"><Goutte x={92} y={62} e={1.2} /></g>
    </>
  ),
  pls: (
    <>
      <Tete x={20} y={62} />
      <Trait d="M34 66L66 70" l={13} />
      <Trait d="M38 62L28 78L12 80" l={6} />
      <Trait d="M68 70L84 52L98 74" l={9} />
      <Trait d="M70 76H110" l={7} />
      <Fin d="M40 40A26 18 0 0 1 84 34M74 26L86 34L78 45" />
    </>
  ),
  flamme: <Flamme x={60} y={52} e={1.35} />,
  danger: (
    <>
      <path d="M60 10L106 82H14Z" strokeWidth={7} />
      <Trait d="M60 36V56" l={8} />
      <circle cx={60} cy={69} r={5} fill="currentColor" stroke="none" />
    </>
  ),
  bouee: (
    <>
      <circle cx={60} cy={36} r={23} strokeWidth={14} />
      <path d="M60 5V21M60 51V67M29 36H45M75 36H91" stroke="var(--fond)" strokeWidth={6} strokeLinecap="butt" />
      <Fin d="M10 80Q20 72 30 80T50 80T70 80T90 80T110 80" />
    </>
  ),
  souffle: (
    <>
      <Couche />
      <Tete x={26} y={44} />
      <Trait d="M38 40L66 36" l={11} />
      <Trait d="M70 38L82 60" l={8} />
      <Trait d="M46 44L44 60" l={6} />
      <g className="souffle"><Fin d="M10 54Q4 46 10 38M100 50V34M94 40L100 33L106 40" /></g>
    </>
  ),
  couverture: (
    <>
      <Tete x={16} y={66} r={9} />
      <path d="M30 80V66Q34 54 60 54H98Q112 56 112 70V80Z" fill="currentColor" stroke="none" />
      <g className="souffle"><Fin d="M52 40Q46 33 52 26T52 12M72 40Q66 33 72 26T72 12M92 40Q86 33 92 26T92 12" /></g>
    </>
  ),
  eclair: <path d="M68 4L30 50H55L46 86L90 36H64Z" fill="currentColor" strokeWidth={3} />,
  air: (
    <>
      <path d="M10 82V10H46V82" strokeWidth={6} />
      <Tete x={74} y={16} />
      <Trait d="M72 31L68 53" l={11} />
      <Trait d="M68 55L80 67L78 82M66 55L60 69L50 79" l={7} />
      <Trait d="M72 33L86 45" l={6} />
      <Fin d="M94 26H114M107 19L114 26L107 33" />
    </>
  ),
  bebe: (
    <>
      <circle cx={60} cy={34} r={25} fill="currentColor" stroke="none" />
      <path d="M38 86Q38 62 60 62Q82 62 82 86Z" fill="currentColor" stroke="none" />
      <Trait d="M42 70L24 58M78 70L96 58" l={9} />
      <path d="M47 30L54 33M73 30L66 33" stroke="var(--fond)" strokeWidth={4} />
      <ellipse cx={60} cy={46} rx={6} ry={5} fill="var(--fond)" stroke="none" />
    </>
  ),
  bebe_dos: (
    <>
      <Trait d="M114 52L26 82" l={8} />
      <circle cx={28} cy={60} r={13} fill="currentColor" stroke="none" />
      <Trait d="M48 54L80 43" l={18} />
      <Trait d="M90 38L106 30" l={7} />
      <g className="frappe"><Trait d="M92 4L70 10L62 24" l={7} /></g>
      <Fin d="M46 30L40 20M76 26L84 20" />
    </>
  ),
  bebe_face: <BebeSurLeDos />,
  bebe_massage: <><BebeSurLeDos /><Trait d="M6 82H114" l={5} /></>,
  stylo: (
    <>
      <Trait d="M12 74H108" l={20} />
      <Trait d="M60 12V34" l={16} />
      <Trait d="M60 42V58" l={4} />
      <Fleche x={28} y={22} long={26} />
    </>
  ),
  proteger: (
    <>
      <rect x={4} y={72} width={34} height={12} rx={6} fill="currentColor" stroke="none" />
      <Tete x={20} y={60} r={9} />
      <Trait d="M36 72L68 77" l={11} />
      <Trait d="M70 77H110" l={9} />
      <Fin d="M8 40A54 40 0 0 1 112 40" />
      <Fin d="M50 54L56 44L62 54L68 44L74 54" />
    </>
  ),
  inhalateur: (
    <>
      <rect x={34} y={6} width={22} height={34} rx={5} fill="currentColor" stroke="none" />
      <path d="M28 34H62V60H84V82H44Q28 82 28 66Z" fill="currentColor" stroke="var(--fond)" strokeWidth={3} />
      <Fin d="M94 64L106 58M94 71H110M94 78L106 84" />
    </>
  ),
  bouteille: (
    <>
      <path d="M50 6H70V22Q86 30 86 44V84H34V44Q34 30 50 22Z" fill="currentColor" stroke="none" />
      <path d="M60 42L75 70H45Z" stroke="var(--fond)" strokeWidth={4} />
      <path d="M60 52V59M60 65V65.1" stroke="var(--fond)" strokeWidth={4} />
    </>
  ),
  scorpion: (
    <>
      <Trait d="M50 60H76" l={18} />
      <Trait d="M84 58Q108 56 104 34Q100 14 82 18" l={7} />
      <Trait d="M82 18L78 30" l={4} />
      <Trait d="M42 54L28 46M42 66L28 74" l={5} />
      <Trait d="M28 46Q12 44 14 30M28 46Q24 36 30 30M28 74Q12 76 14 88M28 74Q24 82 30 88" l={5} />
      <Fin d="M54 70L48 84M64 70L62 86M74 70L78 84M54 50L50 38M66 50L66 37" />
    </>
  ),
  soleil: (
    <>
      <circle cx={60} cy={45} r={18} fill="currentColor" stroke="none" />
      <Trait d="M60 8V15M60 75V82M23 45H30M90 45H97M34 19L39 24M81 66L86 71M34 71L39 66M81 24L86 19" l={6} />
    </>
  ),
  verre: (
    <>
      <path d="M36 12H84L77 82H43Z" strokeWidth={6} />
      <path d="M44 36H76L72 76H48Z" fill="currentColor" stroke="none" />
    </>
  ),
  tenir_tete: (
    <>
      <circle cx={60} cy={42} r={18} fill="currentColor" stroke="none" />
      <path d="M30 88Q32 68 60 68Q88 68 90 88Z" fill="currentColor" stroke="none" />
      <Trait d="M24 6Q22 34 34 52M96 6Q98 34 86 52" l={10} />
    </>
  ),
  sucre: (
    <>
      <rect x={42} y={8} width={34} height={34} rx={6} fill="currentColor" stroke="none" />
      <rect x={22} y={48} width={34} height={34} rx={6} fill="currentColor" stroke="none" />
      <rect x={63} y={48} width={34} height={34} rx={6} fill="currentColor" stroke="none" />
      <path d="M50 17H60M30 57H40M71 57H81" stroke="var(--fond)" strokeWidth={4} />
    </>
  ),
  os: (
    <g transform="rotate(-20 60 45)">
      <Trait d="M26 45H48M72 45H94" l={13} />
      {[[17, 37], [17, 53], [103, 37], [103, 53]].map(([x, y]) => <Tete key={`${x}-${y}`} x={x} y={y} r={10} />)}
      <Fin d="M62 20L56 33L64 45L56 57L62 70" />
    </g>
  ),
  froid: (
    <Trait d="M60 8V82M28 26.5L92 63.5M28 63.5L92 26.5M50 15L60 24L70 15M50 75L60 66L70 75M28 39L41 34L39 20M92 51L79 56L81 70M28 51L41 56L39 70M92 39L79 34L81 20" l={5} />
  ),
  gaz: (
    <>
      <rect x={16} y={32} width={44} height={50} rx={11} fill="currentColor" stroke="none" />
      <Trait d="M38 14V30M28 14H48" l={6} />
      <g className="ondes"><Vagues x={78} /><Vagues x={94} /><Vagues x={110} /></g>
    </>
  ),
  convulsions: (
    <>
      <Couche />
      <g className="presse"><Trait d="M14 48L22 34L30 48L38 34L46 48M66 48L74 34L82 48L90 34L98 48" l={5} /></g>
      <Trait d="M6 86H114" l={4} />
    </>
  ),
  allergie: (
    <>
      <circle cx={60} cy={45} r={36} strokeWidth={6} />
      <Trait d="M42 34H52M68 34H78" l={5} />
      <ellipse cx={60} cy={61} rx={17} ry={8} fill="currentColor" stroke="none" />
      <path d="M48 61H72" stroke="var(--fond)" strokeWidth={3} />
      {[[38, 48], [46, 43], [76, 43], [83, 49], [60, 20]].map(([x, y]) => <Tete key={`${x}-${y}`} x={x} y={y} r={3.5} />)}
    </>
  ),
  poitrine: (
    <>
      <Tete x={60} y={14} r={12} />
      <path d="M26 88V58Q26 32 52 31H68Q94 32 94 58V88Z" fill="currentColor" stroke="none" />
      <path d="M60 76C40 60 42 44 52 44Q59 45 60 51Q61 45 68 44C78 44 80 60 60 76Z" fill="var(--fond)" stroke="none" />
    </>
  ),
  chimique: (
    <>
      <Trait d="M16 12L56 28" l={16} />
      <g className="goutte"><Goutte x={72} y={48} e={0.8} /></g>
      <Trait d="M26 76H84" l={13} />
      <Trait d="M86 72L104 68M86 77H108M86 81L102 86" l={5} />
    </>
  ),
  voiture: (
    <>
      <path d="M8 68V52L26 46L38 24H72L88 46L98 50V68Z" fill="currentColor" strokeWidth={4} />
      <path d="M36 45L43 31H53V45ZM59 31H69L78 45H59Z" fill="var(--fond)" stroke="none" />
      <circle cx={30} cy={70} r={10} fill="currentColor" stroke="var(--fond)" strokeWidth={4} />
      <circle cx={78} cy={70} r={10} fill="currentColor" stroke="var(--fond)" strokeWidth={4} />
      <Fin d="M100 34L108 24M106 44L117 42M92 28L94 14" />
    </>
  ),
}

// Icône de chaque scénario sur l'écran d'accueil.
const SCENARIOS = {
  arret_cardiaque: 'compressions',
  hemorragie: 'sang',
  inconscience: 'evanoui',
  etouffement: 'gorge',
  avc: 'visage',
  brulure: 'flamme',
  noyade: 'bouee',
  electrocution: 'eclair',
  gaz: 'gaz',
  bebe: 'bebe',
  convulsions: 'convulsions',
  allergie: 'allergie',
  poitrine: 'poitrine',
  asthme: 'inhalateur',
  intoxication: 'bouteille',
  chimique: 'chimique',
  envenimation: 'scorpion',
  chaleur: 'soleil',
  accident: 'voiture',
  diabete: 'sucre',
  fracture: 'os',
}

export function Pictogramme({ nom }) {
  return (
    <svg viewBox="0 0 120 90" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {DESSINS[nom] ?? DESSINS.danger}
    </svg>
  )
}

export const PictogrammeScenario = ({ id }) => <Pictogramme nom={SCENARIOS[id]} />
