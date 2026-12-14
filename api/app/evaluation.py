"""Évaluation de la compréhension sur le jeu de test (data/eval/eval_set.jsonl).

Usage :  python -m app.evaluation
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from .main import agent
from .nlu.comprehension import Comprehension

TOUTES_REPONSES = ("oui", "non", "ne_sait_pas", "fait")


def charger_jeu(fichier: Path) -> list[dict]:
    with fichier.open(encoding="utf-8") as f:
        return [json.loads(ligne) for ligne in f if ligne.strip()]


def predire(comp: Comprehension, exemple: dict) -> str | None:
    if exemple["tache"] == "scenario":
        r = comp.scenario(exemple["texte"])
    else:
        r = comp.reponse(exemple["texte"], TOUTES_REPONSES)
    return r.label if r else None


def evaluer(comp: Comprehension, exemples: list[dict]) -> dict:
    """Exactitude par tâche et par langue, avec la liste des erreurs."""
    scores: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    erreurs = []
    for ex in exemples:
        predit = predire(comp, ex)
        juste = predit == ex["attendu"]
        for cle in (ex["langue"], "total"):
            scores[ex["tache"]][cle][0] += juste
            scores[ex["tache"]][cle][1] += 1
        if not juste:
            erreurs.append({**ex, "predit": predit})
    return {
        "exactitude": {
            tache: {langue: round(j / n, 3) for langue, (j, n) in par_langue.items()}
            for tache, par_langue in scores.items()
        },
        "effectifs": {
            tache: {langue: n for langue, (_, n) in par_langue.items()} for tache, par_langue in scores.items()
        },
        "erreurs": erreurs,
    }


def main() -> None:
    from .config import DATA_DIR

    resultat = evaluer(agent().comp, charger_jeu(DATA_DIR / "eval" / "eval_set.jsonl"))
    for tache, par_langue in resultat["exactitude"].items():
        print(f"\n{tache}")
        for langue, score in sorted(par_langue.items()):
            print(f"  {langue:<8} {score:6.1%}  (n={resultat['effectifs'][tache][langue]})")
    print(f"\n{len(resultat['erreurs'])} erreur(s) :")
    for e in resultat["erreurs"]:
        print(f"  [{e['tache']}/{e['langue']}] « {e['texte']} » : attendu {e['attendu']}, prédit {e['predit']}")


if __name__ == "__main__":
    main()
