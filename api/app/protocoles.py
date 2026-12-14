"""Chargement et validation des fiches de protocole (data/protocoles/*.yaml).

Les consignes sont lues mot pour mot dans ces fiches : aucun modèle ne les rédige.
Toute incohérence (étape manquante, transition vers une étape inexistante…)
fait échouer le chargement au démarrage plutôt qu'en pleine urgence.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, NamedTuple

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

REPONSES_PAR_TYPE: dict[str, tuple[str, ...]] = {
    "question": ("oui", "non", "ne_sait_pas"),
    "consigne": ("fait",),
    "fin": (),
}


class Textes(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fr: str
    ar: str
    darija: str

    def en(self, langue: str) -> str:
        return getattr(self, langue)


class Source(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nom: str
    url: str | None = None


class Etape(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["question", "consigne", "fin"]
    texte: Textes
    suite: dict[str, str] = {}

    @model_validator(mode="after")
    def _verifier_suite(self) -> Etape:
        attendues = set(REPONSES_PAR_TYPE[self.type])
        if set(self.suite) != attendues:
            raise ValueError(
                f"une étape « {self.type} » doit avoir exactement les réponses "
                f"{sorted(attendues)}, trouvé {sorted(self.suite)}"
            )
        return self

    @property
    def reponses(self) -> tuple[str, ...]:
        return REPONSES_PAR_TYPE[self.type]


class Protocole(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    version: str
    statut: Literal["brouillon", "valide"]
    priorite: int
    titre: Textes
    sources: list[Source]
    remarque: str | None = None
    debut: str
    entree_escalade: str | None = None
    etapes: dict[str, Etape]

    @property
    def entree(self) -> str:
        """Étape d'entrée quand on bascule vers ce protocole depuis un autre."""
        return self.entree_escalade or self.debut


class Position(NamedTuple):
    protocole: str
    etape: str


class Bibliotheque:
    """Ensemble des fiches, avec résolution des transitions entre étapes et protocoles."""

    def __init__(self, protocoles: dict[str, Protocole]):
        self.protocoles = protocoles
        self._verifier()

    def protocole(self, protocole_id: str) -> Protocole:
        return self.protocoles[protocole_id]

    def etape(self, position: Position) -> Etape:
        return self.protocoles[position.protocole].etapes[position.etape]

    def par_priorite(self) -> list[Protocole]:
        return sorted(self.protocoles.values(), key=lambda p: p.priorite)

    def resoudre(self, protocole_courant: str, cible: str) -> Position:
        """« etape », « protocole:id » ou « protocole:id:etape » -> Position."""
        if not cible.startswith("protocole:"):
            return Position(protocole_courant, cible)
        _, pid, *reste = cible.split(":")
        if pid not in self.protocoles:
            raise KeyError(f"protocole inconnu : {pid}")
        etape = reste[0] if reste else self.protocoles[pid].debut
        return Position(pid, etape)

    def _verifier(self) -> None:
        priorites = [p.priorite for p in self.protocoles.values()]
        if len(priorites) != len(set(priorites)):
            raise ValueError("deux fiches ont la même priorité")
        for p in self.protocoles.values():
            for nom, etape_id in (("debut", p.debut), ("entree_escalade", p.entree_escalade)):
                if etape_id is not None and etape_id not in p.etapes:
                    raise ValueError(f"{p.id} : {nom} « {etape_id} » n'existe pas")
            for eid, etape in p.etapes.items():
                for reponse, cible in etape.suite.items():
                    pos = self.resoudre(p.id, cible)
                    if pos.etape not in self.protocoles[pos.protocole].etapes:
                        raise ValueError(
                            f"{p.id}.{eid} : la réponse « {reponse} » mène à "
                            f"« {cible} », qui n'existe pas"
                        )


def charger_protocoles(dossier: Path) -> Bibliotheque:
    protocoles: dict[str, Protocole] = {}
    for fichier in sorted(dossier.glob("*.yaml")):
        with fichier.open(encoding="utf-8") as f:
            protocole = Protocole.model_validate(yaml.safe_load(f))
        if protocole.id != fichier.stem:
            raise ValueError(f"{fichier.name} : l'id doit être « {fichier.stem} »")
        protocoles[protocole.id] = protocole
    if not protocoles:
        raise ValueError(f"aucune fiche trouvée dans {dossier}")
    return Bibliotheque(protocoles)
