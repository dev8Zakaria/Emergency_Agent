"""Calcule les vecteurs des phrases d'exemple et les range dans data/exemples/vecteurs.json.

    docker compose run --rm vecteurs

À relancer après avoir modifié data/exemples/exemples.jsonl : seules les nouvelles phrases
sont calculées. Le fichier est versionné avec le projet, sinon chaque installation
consommerait plus de la moitié du quota gratuit du jour (1 000 phrases).
"""

from __future__ import annotations

import time

from . import config
from .nlu.gemini import Gemini, GeminiIndisponible
from .nlu.semantique import charger_exemples, charger_vecteurs, enregistrer_vecteurs

LOT = 40
ATTENTE = 26.0  # quota : environ 100 phrases par minute


def main() -> None:
    if not config.CLE_GEMINI:
        raise SystemExit("GOOGLE_API_KEY est vide")
    encodeur = Gemini(config.CLE_GEMINI, config.MODELE_LLM, config.MODELE_EMBEDDING)
    dossier = config.DATA_DIR / "exemples"
    textes = list(dict.fromkeys(e["texte"] for e in charger_exemples(dossier / "exemples.jsonl")))
    connus = charger_vecteurs(dossier / "vecteurs.json", encodeur)
    vecteurs = {t: connus[t] for t in textes if t in connus}
    manquants = [t for t in textes if t not in vecteurs]
    print(f"{len(vecteurs)} vecteurs connus, {len(manquants)} à calculer")
    for debut in range(0, len(manquants), LOT):
        lot = manquants[debut:debut + LOT]
        for _ in range(3):
            try:
                vecteurs.update(zip(lot, encodeur.vecteurs(lot, 60)))
                break
            except GeminiIndisponible:
                time.sleep(65)
        else:
            enregistrer_vecteurs(dossier / "vecteurs.json", encodeur, vecteurs)
            raise SystemExit("Quota atteint : relancez la commande plus tard, elle reprendra ici.")
        enregistrer_vecteurs(dossier / "vecteurs.json", encodeur, vecteurs)
        print(f"{len(vecteurs)}/{len(textes)}", flush=True)
        if debut + LOT < len(manquants):
            time.sleep(ATTENTE)
    enregistrer_vecteurs(dossier / "vecteurs.json", encodeur, vecteurs)


if __name__ == "__main__":
    main()
