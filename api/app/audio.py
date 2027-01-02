"""Fichiers audio des consignes, générés à l'avance (python -m app.generer_audio).

Le nom du fichier dépend du texte : une consigne modifiée n'a plus d'audio tant qu'il
n'est pas régénéré, donc la voix ne peut jamais dire autre chose que l'écran.
Chaque langue a sa voix, la darija aussi.
"""

from __future__ import annotations

import hashlib
import time
from pathlib import Path

RELECTURE = 10  # secondes entre deux lectures du dossier


def nom_fichier(texte: str, langue: str) -> str:
    return hashlib.sha256(f"{langue}|{texte}".encode()).hexdigest()[:16] + ".mp3"


class Audio:
    def __init__(self, dossier: Path):
        self.dossier = dossier
        self._listes: dict[str, tuple[float, frozenset[str]]] = {}

    def url(self, texte: str, langue: str) -> str | None:
        nom = nom_fichier(texte, langue)
        return f"/audio/{langue}/{nom}" if nom in self._noms(langue) else None

    def _noms(self, langue: str) -> frozenset[str]:
        """Fichiers présents. Le dossier est lu d'un coup : un test par fichier prenait 1 s par visiteur."""
        lu, noms = self._listes.get(langue, (0.0, frozenset()))
        if not lu or time.monotonic() - lu > RELECTURE:
            dossier = self.dossier / langue
            noms = frozenset(f.name for f in dossier.iterdir()) if dossier.is_dir() else frozenset()
            self._listes[langue] = time.monotonic(), noms
        return noms
