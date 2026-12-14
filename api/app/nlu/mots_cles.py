"""Couche 1 de compréhension : mots-clés, sans IA.

Deux usages :
- detecter_scenarios : quels scénarios d'urgence un message évoque ;
- classer_reponse : quelle réponse attendue (oui, non, ne_sait_pas, fait) un message exprime.

Les couches 2 (embeddings bge-m3) et 3 (LLM) seront ajoutées au sprint 2 ;
elles ne seront appelées que si cette couche ne trouve rien.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from .normalisation import (
    contient_arabe,
    contient_latin,
    normaliser,
    ressemble_arabizi,
    ressemble_francais,
)

SYSTEMES = ("fr", "arabe", "arabizi")
# Un motif court (« la », « ih », « تم ») doit être un mot entier ;
# un motif plus long peut apparaître dans un mot (préfixes et suffixes de la darija).
_LONGUEUR_MOT_ENTIER = 3


@dataclass(frozen=True)
class Motif:
    texte: str
    label: str
    systeme: str
    regex: re.Pattern[str]


@dataclass(frozen=True)
class Correspondance:
    label: str
    motif: str


def _compiler(texte: str) -> re.Pattern[str]:
    echappe = re.escape(texte)
    if len(texte) <= _LONGUEUR_MOT_ENTIER:
        return re.compile(rf"(?<!\w){echappe}(?!\w)")
    return re.compile(echappe)


class Lexique:
    def __init__(self, entrees: dict[str, dict[str, list[str]]]):
        self.labels = tuple(entrees)
        self.motifs: list[Motif] = []
        for label, par_systeme in entrees.items():
            inconnus = set(par_systeme) - set(SYSTEMES)
            if inconnus:
                raise ValueError(f"{label} : systèmes d'écriture inconnus {sorted(inconnus)}")
            for systeme, mots in par_systeme.items():
                for mot in mots:
                    norm = normaliser(str(mot))
                    if norm:
                        self.motifs.append(Motif(norm, label, systeme, _compiler(norm)))

    @classmethod
    def depuis_fichier(cls, fichier: Path) -> Lexique:
        with fichier.open(encoding="utf-8") as f:
            return cls(yaml.safe_load(f))

    def correspondances(self, texte: str, labels: set[str] | None = None) -> list[Correspondance]:
        norm = normaliser(texte)
        if not norm:
            return []
        systemes = _systemes_a_tester(norm)
        return [
            Correspondance(m.label, m.texte)
            for m in self.motifs
            if m.systeme in systemes
            and (labels is None or m.label in labels)
            and m.regex.search(norm)
        ]

    def classer(self, texte: str, labels: set[str]) -> Correspondance | None:
        """Le label du motif le plus long ; None si rien ou égalité entre deux labels."""
        trouvees = self.correspondances(texte, labels)
        if not trouvees:
            return None
        trouvees.sort(key=lambda c: len(c.motif), reverse=True)
        meilleure = trouvees[0]
        ex_aequo = {c.label for c in trouvees if len(c.motif) == len(meilleure.motif)}
        return meilleure if len(ex_aequo) == 1 else None


def _systemes_a_tester(norm: str) -> set[str]:
    systemes: set[str] = set()
    if contient_arabe(norm):
        systemes.add("arabe")
    if contient_latin(norm) or any(c.isdigit() for c in norm):
        systemes.add("fr")  # la darija mélange souvent des mots français
        if ressemble_arabizi(norm) or not ressemble_francais(norm):
            systemes.add("arabizi")
    return systemes
