"""Point d'entrée unique de la compréhension, utilisé par le graphe et l'évaluation."""

from __future__ import annotations

from dataclasses import dataclass

from ..protocoles import REPONSES_PAR_TYPE, Bibliotheque
from .mots_cles import Lexique

ETIQUETTES_REPONSE = {label for labels in REPONSES_PAR_TYPE.values() for label in labels}


@dataclass(frozen=True)
class Resultat:
    label: str
    motif: str
    couche: str = "mots_cles"


class Comprehension:
    def __init__(self, bibliotheque: Bibliotheque, scenarios: Lexique, reponses: Lexique):
        inconnus = set(scenarios.labels) - set(bibliotheque.protocoles)
        if inconnus:
            raise ValueError(f"lexique des scénarios : pas de fiche pour {sorted(inconnus)}")
        inconnus = set(reponses.labels) - ETIQUETTES_REPONSE
        if inconnus:
            raise ValueError(f"lexique des réponses : étiquettes inconnues {sorted(inconnus)}")
        self.bibliotheque = bibliotheque
        self.scenarios = scenarios
        self.reponses = reponses

    def scenario(self, texte: str, plus_grave_que: int | None = None) -> Resultat | None:
        """Le scénario évoqué le plus prioritaire.

        plus_grave_que : ne garder que les scénarios de priorité strictement
        meilleure (plus petite) — sert à détecter une aggravation en cours de guidage.
        """
        candidats = []
        for c in self.scenarios.correspondances(texte):
            priorite = self.bibliotheque.protocole(c.label).priorite
            if plus_grave_que is None or priorite < plus_grave_que:
                candidats.append((priorite, -len(c.motif), c))
        if not candidats:
            return None
        _, _, meilleure = min(candidats, key=lambda t: (t[0], t[1]))
        return Resultat(meilleure.label, meilleure.motif)

    def reponse(self, texte: str, attendues: tuple[str, ...]) -> Resultat | None:
        """La réponse exprimée, parmi celles attendues à l'étape en cours.

        À une consigne, « oui » vaut « c'est fait ».
        """
        labels = set(attendues)
        if "fait" in labels:
            labels.add("oui")
        c = self.reponses.classer(texte, labels)
        if c is None:
            return None
        label = "fait" if c.label == "oui" and "oui" not in attendues else c.label
        return Resultat(label, c.motif)
