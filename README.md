# Emergency_Agent — assistant agentique de premiers secours

Application qui guide un témoin non formé, pas à pas, pendant une urgence vitale au Maroc
(français, arabe standard, darija). Les consignes sont lues **mot pour mot** dans des fiches
de protocole ; aucun modèle d'IA ne les rédige.

## Équipe

Assadiki Zakaria · Aourarh Youssef · Abbou Mohamed



## Ce qui fonctionne (sprint 1)

- 6 fiches de protocole validées automatiquement : arrêt cardiaque, hémorragie, inconscience,
  étouffement, AVC, brûlure.
- Graphe LangGraph : démarrage, avancement le long des transitions des fiches, **bascule vers un
  scénario plus grave** (ex. « il ne respire plus » pendant une hémorragie), demande de précision.
- Compréhension par mots-clés (couche 1, sans IA) en français, arabe, darija et arabizi.
- API `/chat` : numéros d'urgence à chaque réponse, consigne de l'étape, boutons de réponse.
- 36 tests automatisés et un jeu de test multilingue de 137 phrases.

À venir : couche embeddings (bge-m3 + Qdrant) et repli LLM (Gemini) au sprint 2, application mobile,
voix et mise en ligne au sprint 3. La voix utilisera Gemini, en français et en arabe standard
(en darija, le texte reste en darija mais l'audio est en arabe standard).

## Structure

```
.
├── docker-compose.yml        # caddy + api + qdrant (+ service « tests »)
├── caddy/Caddyfile           # reverse proxy, HTTPS automatique en production
├── api/
│   ├── Dockerfile            # cibles « test » et « runtime »
│   ├── app/
│   │   ├── main.py           # FastAPI : /health, /protocoles, /chat
│   │   ├── agent.py          # graphe LangGraph
│   │   ├── protocoles.py     # chargement + validation des fiches
│   │   ├── interface.py      # numéros d'urgence, messages, boutons
│   │   ├── evaluation.py     # score de la compréhension sur le jeu de test
│   │   └── nlu/              # normalisation, mots-clés, compréhension
│   └── tests/
└── data/
    ├── protocoles/*.yaml     # une fiche par scénario
    ├── lexique/*.yaml        # mots-clés (scénarios, réponses)
    ├── eval/eval_set.jsonl   # jeu de test multilingue
    └── interface.yaml        # textes fixes de l'interface
```

## Lancer le projet

Prérequis : Docker Desktop démarré.

```bash
cp .env.example .env              # puis remplir les clés (utilisées à partir du sprint 2)
docker compose up -d --build      # http://localhost
```

Documentation interactive de l'API : http://localhost/docs

Exemple :

```bash
curl -X POST http://localhost/chat -H "Content-Type: application/json" \
     -d '{"message": "il ne respire plus"}'
```

Renvoyez le `session_id` reçu à chaque appel suivant, avec soit `message` (texte libre),
soit `bouton` (une `valeur` parmi les `boutons` reçus).

## Tests

```bash
docker compose run --rm tests                          # tous les tests
docker compose run --rm tests python -m app.evaluation # score détaillé du jeu de test
```

Les tests tournent dans Docker : sous Windows, Smart App Control bloque une bibliothèque native
utilisée par LangGraph (`meteorjson`) dans un environnement Python local.

## Modifier le contenu

- **Fiche de protocole** : éditer `data/protocoles/<id>.yaml`. Chaque étape est une `question`
  (réponses `oui` / `non` / `ne_sait_pas`), une `consigne` (réponse `fait`) ou une `fin`.
  Une transition vise une étape (`appel_secours`) ou un autre protocole
  (`protocole:arret_cardiaque:appel_secours`). L'API refuse de démarrer si une fiche est incohérente.
- **Mots-clés** : `data/lexique/*.yaml`. Après modification, relancer les tests.
- **Jeu de test** : ajouter des lignes à `data/eval/eval_set.jsonl`. Pour une mesure honnête,
  les phrases doivent être écrites par quelqu'un qui n'a pas rédigé le lexique.

## Équipe

Assadiki Zakaria · Aourarh Youssef · Abbou Mohamed
