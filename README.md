# Emergency_Agent — assistant agentique de premiers secours

Application qui guide un témoin non formé, pas à pas, pendant une urgence vitale au Maroc
(français, arabe standard, darija). Les consignes sont lues **mot pour mot** dans des fiches
de protocole ; aucun modèle d'IA ne les rédige.

## Équipe

Assadiki Zakaria · Aourarh Youssef · Abbou Mohamed

## Ce qui fonctionne (sprint 2)

- **Application mobile** (PWA) en français, arabe standard et darija : une consigne à la fois,
  pictogramme, voix, gros boutons, message libre, rythme des compressions à 110/min.
- **21 situations**, rangées en quatre familles :
  - *urgence vitale* : arrêt cardiaque, inconscience, étouffement, hémorragie, bébé qui s'étouffe, noyade ;
  - *malaise ou maladie* : douleur dans la poitrine, AVC, convulsions, asthme, allergie grave, malaise du
    diabétique, coup de chaleur ;
  - *accident ou blessure* : accident ou grosse chute, os cassé, brûlure, électrocution ;
  - *poison, gaz ou piqûre* : produit avalé, produit sur la peau ou les yeux, gaz, scorpion ou serpent
    (avec le centre antipoison, 0801 000 180).
- **Bascule vers une situation plus grave** : « il ne respire plus » pendant une hémorragie ouvre l'arrêt cardiaque.
- **Parler au lieu d'écrire** : on touche le micro, on parle en français, en arabe ou en darija, et
  l'enregistrement s'arrête seul à la fin de la phrase. Le texte entendu est affiché, puis traité comme un message écrit.
- **Pas de question inutile** : une question n'est posée que si la réponse change le geste à faire. Ce que le
  témoin a déjà dit (« il ne respire plus ») ou déjà fait (secours appelés) n'est pas redemandé, et les boutons
  disent la vraie réponse (« C'est sorti », « Toujours bloqué », « Il s'est évanoui »).
- **Compréhension en 3 couches** : mots-clés, puis phrases d'exemple (embeddings Gemini + Qdrant),
  puis LLM Gemini. Le LLM choisit une étiquette dans une liste fermée ; il n'écrit jamais de consigne.
- **Journal de l'assistant** : l'écran montre ce qu'il a compris, comment, et ce qu'il a décidé.
- **Voix** enregistrée dans les trois langues, darija comprise.
- **Position et repère connu** (OpenStreetMap) et **bilan à lire aux secours** : heure, lieu, situation,
  âge, conscience, respiration, gestes faits.
- **Sans réseau**, le guidage continue avec les boutons ; les réponses sont envoyées au retour du réseau.
- Numéros 141, 15 et 112 toujours visibles.

- **En ligne en HTTPS** à la demande, avec une limite de requêtes par visiteur qui n'interrompt jamais le guidage.

Encore au sprint 3 : anticipation, tests utilisateurs.

Les fiches ont encore le statut `brouillon` : elles doivent être relues par un secouriste.

## Structure

```
.
├── docker-compose.yml        # caddy + api + qdrant (+ outils : tests, audio, vecteurs)
├── caddy/Caddyfile           # sert l'application et les audios, relaie l'API
├── web/                      # application React (PWA)
│   ├── public/sw.js          # cache hors ligne
│   └── src/
│       ├── App.jsx           # état de l'application et mise en page
│       ├── Guide.jsx         # accueil et étapes
│       ├── Micro.jsx         # bouton et état du micro
│       ├── dictee.js         # enregistrement, arrêt automatique, WAV
│       ├── Agent.jsx         # journal de l'assistant
│       ├── Bilan.jsx         # résumé pour les secours
│       ├── moteur.js         # suite du guidage sans réseau
│       ├── son.js            # voix et rythme
│       └── pictogrammes.jsx
├── api/
│   ├── app/
│   │   ├── main.py           # API FastAPI
│   │   ├── agent.py          # graphe LangGraph
│   │   ├── protocoles.py     # chargement + validation des fiches
│   │   ├── nlu/              # mots-clés, similarité, LLM, transcription, masquage, décision
│   │   ├── sessions.py       # SQLite, effacement après 24 h
│   │   ├── localisation.py   # position -> repère connu
│   │   ├── bilan.py          # résumé pour les secours
│   │   ├── generer_audio.py  # voix des consignes, produite à l'avance et vérifiée
│   │   ├── vectoriser.py     # vecteurs des phrases d'exemple
│   │   └── evaluation.py     # score de la compréhension
│   └── tests/
└── data/
    ├── protocoles/*.yaml     # une fiche par scénario
    ├── lexique/*.yaml        # mots-clés, réponses, prénoms à masquer
    ├── exemples/             # phrases d'exemple et leurs vecteurs
    ├── audio/                # voix des consignes
    ├── eval/                 # jeux de test
    └── interface.yaml        # textes fixes
```

## Lancer le projet

Prérequis : Docker Desktop démarré.

```bash
cp .env.example .env              # puis remplir GOOGLE_API_KEY (Gemini, gratuit)
docker compose up -d --build      # http://localhost
```

Sans clé, l'application fonctionne avec les mots-clés et les boutons seulement.

La position, le micro, l'installation sur l'écran d'accueil et le mode hors ligne exigent HTTPS ou `localhost` :
depuis un téléphone, mettre l'application en ligne (ci-dessous). Sur ordinateur, utiliser l'affichage mobile
du navigateur (F12).

### Mettre en ligne

```bash
docker compose up -d tunnel       # ouvre l'accès
docker compose logs tunnel        # affiche l'adresse https://….trycloudflare.com
docker compose stop tunnel        # coupe l'accès
```

L'application tourne sur ce PC ; Cloudflare Tunnel lui donne une adresse HTTPS gratuite, sans compte ni port à
ouvrir. Le PC doit rester allumé, et l'adresse change à chaque démarrage du tunnel. Les échanges passent par Cloudflare.

Limites par visiteur (`api/app/limites.py`) : 240 requêtes par minute, 20 messages par minute et 200 par jour
analysés par l'IA, 10 phrases dictées par minute et 100 par jour. Au-delà, l'application continue avec les
mots-clés et les boutons. Les quotas gratuits de Gemini restent communs à tous les visiteurs.

Documentation interactive de l'API : http://localhost/docs

Exemple :

```bash
curl -X POST http://localhost/chat -H "Content-Type: application/json" \
     -d '{"message": "il ne respire plus"}'
```

Renvoyez le `session_id` reçu à chaque appel suivant, avec soit `message` (texte libre),
soit `bouton` (une `valeur` parmi les `boutons` reçus).

## Tests et évaluation

```bash
docker compose run --rm tests                                                   # tests automatisés
docker compose run --rm tests python -m app.evaluation                          # mots-clés seuls
docker compose exec api python -m app.evaluation --couches --jeu inedit         # les trois couches
```

Reconnaissance de la situation parmi 21, sur 464 phrases jamais vues (`data/eval/inedit.jsonl`),
mesurée le 1er janvier 2027 :

| | Français | Arabe | Darija | Arabizi | Total |
|---|---|---|---|---|---|
| Trois couches | 87 % | 86 % | 84 % | 85 % | **85 %** |

Avec 6 situations seulement, le score était de 96 % : plus il y a de situations, plus certaines se ressemblent.
Cette mesure a montré que la similarité décidait mal toute seule (76 % de justes, contre 91 % pour le LLM) ;
depuis, elle ne décide plus sans l'accord des mots-clés, sauf si le LLM est en panne. Sur ses 34 erreurs,
27 sont corrigées (vérifié avec le LLM de secours), et 44 phrases déjà justes sur 45 le restent.
La mesure complète est à refaire avec cette règle.

Limites : les phrases ont été écrites par des modèles Gemini, pas par de vrais témoins. Beaucoup sont vagues et
conviennent à deux fiches (« il tremble et transpire » : diabète ou convulsions). Réponses libres pendant le
guidage (« oui », « c'est fait »…) : 80 % sur 128 phrases ; les boutons restent toujours affichés.

Les tests tournent dans Docker : sous Windows, Smart App Control bloque une bibliothèque native
utilisée par LangGraph (`meteorjson`) dans un environnement Python local.

## Modifier le contenu

- **Nouvelle situation** : une fiche dans `data/protocoles/`, son `id` dans un groupe de `data/interface.yaml`,
  ses mots-clés dans `data/lexique/scenarios.yaml`, quelques phrases d'exemple, son icône dans
  `web/src/pictogrammes.jsx` et sa couleur dans `web/src/styles.css`.
- **Fiche de protocole** : éditer `data/protocoles/<id>.yaml`. Chaque étape est une `question`
  (réponses `oui` / `non` / `ne_sait_pas`), une `consigne` (réponse `fait`) ou une `fin`.
  Une transition vise une étape (`appel_secours`) ou un autre protocole
  (`protocole:arret_cardiaque:appel_secours`). L'API refuse de démarrer si une fiche est incohérente.
- **Mots-clés** : `data/lexique/*.yaml`. Après modification, relancer les tests.
- **Phrases d'exemple** : `data/exemples/exemples.jsonl`, puis `docker compose run --rm vecteurs`.
- **Voix** : après toute modification d'une consigne, `docker compose run --rm audio`. Chaque audio est
  retranscrit et refusé s'il ne dit pas exactement la fiche. Tant qu'un audio manque, la voix de
  l'appareil lit le texte (Edge a deux voix marocaines).
- **Jeu de test** : ajouter des lignes à `data/eval/eval_set.jsonl`. Pour une mesure honnête,
  les phrases doivent être écrites par quelqu'un qui n'a pas rédigé le lexique.

## Quotas gratuits de Gemini

Le projet n'utilise que l'offre gratuite. Limites constatées en décembre 2026 : 15 messages par minute
et 500 par jour pour chaque LLM (un second modèle prend le relais), 1 000 phrases par jour pour les
embeddings. Micro : 300 phrases par jour, puis 25 avec un second modèle, puis les LLM prennent le relais.
Attention : `docker compose run --rm audio` utilise les mêmes 300 transcriptions pour vérifier les voix.
Au-delà, l'application continue avec les mots-clés et les boutons.

## Données personnelles

- Noms, téléphones, e-mails et numéros de CIN sont masqués avant tout appel à Gemini. Si le masquage
  échoue, rien n'est envoyé.
- **La voix du témoin ne peut pas être masquée** : elle est envoyée telle quelle à Gemini pour être transcrite.
  C'est écrit en bas de l'écran d'accueil. Notre serveur ne garde ni l'audio ni le texte.
- Le texte des messages n'est jamais enregistré ni journalisé. La session (étapes, réponses, position)
  est effacée après 24 heures.
- La position est envoyée à Nominatim (OpenStreetMap) pour trouver le repère, sans identifiant de session.
- L'offre gratuite de Gemini autorise Google à utiliser les textes et les voix reçus : elle convient à une
  démonstration, pas à un service réel.

Adresses et repères : © les contributeurs d'OpenStreetMap (licence ODbL).
