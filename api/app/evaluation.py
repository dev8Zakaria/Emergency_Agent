"""Évaluation de la compréhension sur un jeu de test.

    python -m app.evaluation                          mots-clés seuls, sans réseau
    python -m app.evaluation --couches                les trois couches (appelle Gemini)
    python -m app.evaluation --couches --jeu inedit   autre fichier de data/eval/
    python -m app.evaluation --calibrer               seuils de la couche 2

Avec --couches, les quotas gratuits sont attendus : compter quelques minutes.
"""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

from . import config
from .main import agent, construire_comprehension
from .nlu.comprehension import Comprehension
from .nlu.gemini import Gemini, GeminiIndisponible

TOUTES_REPONSES = ("oui", "non", "ne_sait_pas", "fait")
# Étapes utilisées comme contexte pour classer les réponses du jeu de test.
QUESTION = ("inconscience", "verifier_respiration")
CONSIGNE = ("inconscience", "liberer_voies")


def charger_jeu(fichier: Path) -> list[dict]:
    with fichier.open(encoding="utf-8") as f:
        return [json.loads(ligne) for ligne in f if ligne.strip()]


def predire(comp: Comprehension, exemple: dict, couches: bool = False) -> tuple[str | None, str | None]:
    """(étiquette, couche qui a décidé)"""
    texte = exemple["texte"]
    if exemple["tache"] == "scenario":
        r = comp.analyser_scenario(texte) if couches else comp.scenario(texte)
    elif couches:
        pid, eid = CONSIGNE if exemple["attendu"] == "fait" else QUESTION
        protocole = comp.bibliotheque.protocole(pid)
        reponse, aggravation = comp.analyser_tour(texte, protocole, protocole.etapes[eid])
        # « il ne respire plus » bascule vers l'arrêt cardiaque, comme le ferait la réponse « non ».
        r = reponse or aggravation
        if r and r.label == "arret_cardiaque":
            return "non", r.couche
    else:
        r = comp.reponse(texte, TOUTES_REPONSES)
    return (r.label, r.couche) if r else (None, None)


def evaluer(comp: Comprehension, exemples: list[dict], couches: bool = False) -> dict:
    """Exactitude par tâche et par langue, avec la liste des erreurs."""
    scores: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    erreurs = []
    par_couche: dict[str, Counter] = defaultdict(Counter)
    durees: list[float] = []
    for ex in exemples:
        debut = time.perf_counter()
        predit, couche = predire(comp, ex, couches)
        durees.append(time.perf_counter() - debut)
        juste = predit == ex["attendu"]
        par_couche[couche or "aucune"]["juste" if juste else "faux"] += 1
        for cle in (ex["langue"], "total"):
            scores[ex["tache"]][cle][0] += juste
            scores[ex["tache"]][cle][1] += 1
        if not juste:
            erreurs.append({**ex, "predit": predit, "couche": couche})
    return {
        "exactitude": {
            tache: {langue: round(j / n, 3) for langue, (j, n) in par_langue.items()}
            for tache, par_langue in scores.items()
        },
        "effectifs": {
            tache: {langue: n for langue, (_, n) in par_langue.items()} for tache, par_langue in scores.items()
        },
        "erreurs": erreurs,
        "couches": {c: dict(n) for c, n in par_couche.items()},
        "durees": sorted(durees),
    }


class GeminiPatient(Gemini):
    """Attend le quota au lieu de passer en mode dégradé, pour mesurer les couches et non le quota."""

    def _appeler(self, service: str, chemin: str, corps: dict, delai: float) -> dict:
        for _ in range(20):
            self._pause.clear()
            try:
                return super()._appeler(service, chemin, corps, max(delai, 15.0))
            except GeminiIndisponible:
                time.sleep(10)
        raise GeminiIndisponible("quota épuisé")


def calibrer(comp: Comprehension, exemples: list[dict]) -> None:
    """Couverture et exactitude de la couche 2 pour plusieurs seuils."""
    voisins = [(comp.index.voisinage(comp._masque(e["texte"])), e["attendu"])
               for e in exemples if e["tache"] == "scenario"]
    print(f"{len(voisins)} phrases")
    for seuil in (0.75, 0.80, 0.85):
        for marge in (0.01, 0.02, 0.03, 0.04):
            comp.index.seuil, comp.index.marge = seuil, marge
            sures = [(v, a) for v, a in voisins if comp.index.est_sur(v)]
            justes = sum(v.label == a for v, a in sures)
            print(f"  seuil {seuil:.2f} marge {marge:.2f} : répond à {len(sures) / len(voisins):4.0%}, "
                  f"juste {justes / max(1, len(sures)):6.1%}")


def main() -> None:
    options = argparse.ArgumentParser()
    options.add_argument("--couches", action="store_true")
    options.add_argument("--calibrer", action="store_true")
    options.add_argument("--jeu", default="eval_set")
    args = options.parse_args()
    exemples = charger_jeu(config.DATA_DIR / "eval" / f"{args.jeu}.jsonl")

    comp = agent().comp
    if args.couches or args.calibrer:
        if not config.CLE_GEMINI:
            raise SystemExit("GOOGLE_API_KEY est vide : les couches 2 et 3 ne peuvent pas être évaluées.")
        from .nlu.semantique import charger_exemples, charger_vecteurs

        comp = construire_comprehension(agent().bib)
        comp.llm = comp.index.encodeur = GeminiPatient(
            config.CLE_GEMINI, config.MODELE_LLM, config.MODELE_EMBEDDING)  # sans secours : un seul modèle mesuré
        dossier = config.DATA_DIR / "exemples"
        comp.index.synchroniser(charger_exemples(dossier / "exemples.jsonl"),
                                charger_vecteurs(dossier / "vecteurs.json", comp.index.encodeur))
        if args.calibrer:
            return calibrer(comp, exemples)

    resultat = evaluer(comp, exemples, args.couches)
    for tache, par_langue in resultat["exactitude"].items():
        print(f"\n{tache}")
        for langue, score in sorted(par_langue.items()):
            print(f"  {langue:<8} {score:6.1%}  (n={resultat['effectifs'][tache][langue]})")
    print("\ncouche qui décide :")
    for couche, n in resultat["couches"].items():
        print(f"  {couche:<10} {n.get('juste', 0):>4} justes, {n.get('faux', 0):>3} faux")
    print(f"\n{len(resultat['erreurs'])} erreur(s) :")
    for e in resultat["erreurs"]:
        print(f"  [{e['tache']}/{e['langue']}/{e['couche']}] « {e['texte']} » : "
              f"attendu {e['attendu']}, prédit {e['predit']}")


if __name__ == "__main__":
    main()
