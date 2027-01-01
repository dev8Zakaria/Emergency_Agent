"""Chargement et validation des fiches de protocole (data/protocoles/*.yaml).

Les consignes sont lues mot pour mot dans ces fiches : aucun modèle ne les rédige.
Toute incohérence (étape manquante, transition vers une étape inexistante…)
fait échouer le chargement au démarrage plutôt qu'en pleine urgence.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, NamedTuple

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

# Réponses possibles à une étape, dans l'ordre d'affichage. Seules les facultatives peuvent manquer.
# aggravation : « il s'est évanoui », « il ne respire plus »… en un appui.
REPONSES_PAR_TYPE: dict[str, tuple[str, ...]] = {
    "question": ("oui", "non", "ne_sait_pas", "aggravation"),
    "consigne": ("fait", "aggravation"),
    "fin": ("aggravation",),
}
FACULTATIVES = {"ne_sait_pas", "aggravation"}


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


class EffetBilan(BaseModel):
    """Ce qu'une réponse apprend au bilan secouriste."""

    model_config = ConfigDict(extra="forbid")

    conscience: Literal["presente", "absente", "inconnue"] | None = None
    respiration: Literal["normale", "difficile", "bloquee", "absente", "inconnue"] | None = None
    observation: Textes | None = None


class Etape(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["question", "consigne", "fin"]
    pictogramme: str | None = None  # web/src/pictogrammes.jsx
    texte: Textes
    geste: Textes | None = None  # nom du geste dans le bilan
    appel: bool = False  # étape « appelez le 141 » : sautée si c'est déjà fait
    telephone: str | None = Field(None, pattern=r"^\d{3,10}$")  # autre numéro à appeler (centre antipoison)
    boutons: dict[str, Textes] = {}  # texte propre à l'étape (« C'est sorti » plutôt que « Oui »)
    metronome: int | None = Field(None, ge=100, le=120)  # compressions par minute
    bilan: dict[str, EffetBilan] = {}  # réponse -> effet
    suite: dict[str, str] = {}

    @model_validator(mode="after")
    def _verifier_suite(self) -> Etape:
        attendues = set(REPONSES_PAR_TYPE[self.type])
        if not attendues - FACULTATIVES <= set(self.suite) <= attendues:
            raise ValueError(
                f"une étape « {self.type} » doit avoir les réponses {sorted(attendues - FACULTATIVES)} "
                f"et au plus {sorted(attendues)}, trouvé {sorted(self.suite)}"
            )
        for nom in ("bilan", "boutons"):
            if inconnues := set(getattr(self, nom)) - set(self.suite):
                raise ValueError(f"{nom} : réponses absentes de « suite » {sorted(inconnues)}")
        if self.geste and self.type == "fin":
            raise ValueError("« geste » n'a pas de sens sur une fin")
        if self.appel and self.type != "consigne":
            raise ValueError("« appel » n'a de sens que sur une consigne")
        return self

    @property
    def sujets(self) -> frozenset[str]:
        """Ce sur quoi porte la question, pour savoir lire « il respire » ou « il bouge pas »."""
        oui, non = self.bilan.get("oui") or EffetBilan(), self.bilan.get("non") or EffetBilan()
        sujets = set()
        if oui.respiration == "normale":
            sujets.add("respiration")
        if non.conscience == "absente":
            sujets.add("conscience")
        if non.respiration == "bloquee":
            sujets.add("sortie" if oui.respiration == "normale" else "toux")
        return frozenset(sujets)

    @property
    def reponses(self) -> tuple[str, ...]:
        return tuple(r for r in REPONSES_PAR_TYPE[self.type] if r in self.suite)


class Protocole(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    version: str
    statut: Literal["brouillon", "valide"]
    priorite: int
    titre: Textes
    description: str  # pour le LLM : quand choisir cette fiche
    # Seules ces situations interrompent une autre fiche en cours (« il ne respire plus » pendant une brûlure).
    urgence_vitale: bool = False
    sources: list[Source]
    remarque: str | None = None
    debut: str
    # Entrées plus loin dans la fiche, pour ne pas redemander ce que le témoin vient de dire.
    entree_message: str | None = None  # situation décrite avec des mots (et non choisie au bouton)
    entree_sans_respiration: str | None = None  # « il ne respire plus »
    entree_escalade: str | None = None  # bascule depuis une autre fiche
    bilan_escalade: EffetBilan | None = None  # ce que la bascule elle-même nous apprend
    etapes: dict[str, Etape]

    @property
    def entree(self) -> str:
        """Étape d'entrée quand on bascule vers ce protocole depuis un autre."""
        return self.entree_escalade or self.entree_message or self.debut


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

    def existe(self, position: Position) -> bool:
        """Faux pour une étape retirée d'une fiche depuis le début de la session."""
        p = self.protocoles.get(position.protocole)
        return p is not None and position.etape in p.etapes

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
            for nom in ("debut", "entree_message", "entree_sans_respiration", "entree_escalade"):
                etape_id = getattr(p, nom)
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
