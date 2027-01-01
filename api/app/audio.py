"""Fichiers audio des consignes, générés à l'avance (python -m app.generer_audio).

Le nom du fichier dépend du texte : une consigne modifiée n'a plus d'audio tant qu'il
n'est pas régénéré, donc la voix ne peut jamais dire autre chose que l'écran.
Chaque langue a sa voix, la darija aussi.
"""

from __future__ import annotations

import hashlib
from pathlib import Path


def nom_fichier(texte: str, langue: str) -> str:
    return hashlib.sha256(f"{langue}|{texte}".encode()).hexdigest()[:16] + ".mp3"


class Audio:
    def __init__(self, dossier: Path):
        self.dossier = dossier

    def url(self, texte: str, langue: str) -> str | None:
        nom = nom_fichier(texte, langue)
        return f"/audio/{langue}/{nom}" if (self.dossier / langue / nom).exists() else None
