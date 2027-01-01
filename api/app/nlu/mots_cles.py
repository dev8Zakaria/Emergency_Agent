"""Couche 1 de compréhension : mots-clés, sans IA.

Deux usages :
- correspondances : quels scénarios d'urgence un message évoque ;
- classer : quelle réponse attendue (oui, non, ne_sait_pas, fait) un message exprime.

Les couches 2 (semantique.py) et 3 (gemini.py) prennent le relais quand elle hésite.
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


class LexiqueReponses:
    """Réponses générales (« oui », « صافي ») et phrases liées au sujet de la question.

    « il respire » vaut « oui » à « Respire-t-il normalement ? », mais ne répond pas à
    « Un bras retombe-t-il ? » : ces phrases ne servent qu'aux étapes du même sujet.
    """

    def __init__(self, entrees: dict):
        entrees = dict(entrees)
        self.par_sujet: dict[str, dict] = entrees.pop("sujets", {})
        # Ce que le premier message affirme déjà (« il ne respire plus »).
        self.faits = Lexique(entrees.pop("faits", {}))
        self._generales = entrees
        self.labels = tuple(set(entrees).union(*self.par_sujet.values()))
        self._lexiques: dict[frozenset[str], Lexique] = {}

    @classmethod
    def depuis_fichier(cls, fichier: Path) -> LexiqueReponses:
        with fichier.open(encoding="utf-8") as f:
            return cls(yaml.safe_load(f))

    def pour(self, sujets: frozenset[str] | None) -> Lexique:
        """Lexique d'une étape ; None = tous les sujets."""
        cle = frozenset(self.par_sujet) if sujets is None else sujets & frozenset(self.par_sujet)
        if cle not in self._lexiques:
            entrees = {label: {s: list(m) for s, m in d.items()} for label, d in self._generales.items()}
            for sujet in cle:
                for label, par_systeme in self.par_sujet[sujet].items():
                    for systeme, mots in par_systeme.items():
                        entrees.setdefault(label, {}).setdefault(systeme, []).extend(mots)
            self._lexiques[cle] = Lexique(entrees)
        return self._lexiques[cle]


def _systemes_a_tester(norm: str) -> set[str]:
    systemes: set[str] = set()
    if contient_arabe(norm):
        systemes.add("arabe")
    if contient_latin(norm) or any(c.isdigit() for c in norm):
        systemes.add("fr")  # la darija mélange souvent des mots français
        if ressemble_arabizi(norm) or not ressemble_francais(norm):
            systemes.add("arabizi")
    return systemes
