"""Textes fixes de l'interface : numéros d'urgence, messages, libellés des boutons."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

from .protocoles import Textes


class NumeroUrgence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    numero: str
    nom: Textes


class Interface(BaseModel):
    model_config = ConfigDict(extra="forbid")

    numeros_urgence: list[NumeroUrgence]
    messages: dict[str, Textes]
    boutons: dict[str, Textes]


def charger_interface(fichier: Path) -> Interface:
    with fichier.open(encoding="utf-8") as f:
        return Interface.model_validate(yaml.safe_load(f))
