"""Limitation de débit par visiteur : une seule personne ne doit pas épuiser les quotas gratuits de Gemini.

Le guidage ne s'arrête jamais : sans IA, /chat continue avec les mots-clés et les boutons.
Les seuils sont larges, car une salle de classe ou un opérateur mobile partage souvent une seule adresse.
Les adresses restent en mémoire, au plus un jour ; elles ne sont ni enregistrées ni journalisées.
"""

from __future__ import annotations

import ipaddress
import threading
import time
from collections import deque
from collections.abc import Callable

from fastapi import Request

MINUTE, JOUR = 60, 86_400
# (nombre maximal, durée en secondes)
REGLES = {
    "requetes": ((240, MINUTE),),
    "ia": ((20, MINUTE), (200, JOUR)),
    "voix": ((10, MINUTE), (100, JOUR)),
}
VISITEURS_MAX = 5000


class Limites:
    def __init__(self, regles: dict[str, tuple[tuple[int, int], ...]] = REGLES,
                 horloge: Callable[[], float] = time.monotonic):
        self.regles = regles
        self._horloge = horloge
        self._passages: dict[tuple[str, str], deque[float]] = {}
        self._verrou = threading.Lock()

    def autoriser(self, regle: str, visiteur: str) -> bool:
        """Compte un passage et dit s'il est permis. Un refus ne compte pas."""
        seuils = self.regles[regle]
        with self._verrou:
            maintenant = self._horloge()
            if len(self._passages) > VISITEURS_MAX:
                self._nettoyer(maintenant)
            passages = self._passages.setdefault((regle, visiteur), deque())
            while passages and passages[0] <= maintenant - max(duree for _, duree in seuils):
                passages.popleft()
            if any(sum(t > maintenant - duree for t in passages) >= maximum for maximum, duree in seuils):
                return False
            passages.append(maintenant)
            return True

    def _nettoyer(self, maintenant: float) -> None:
        for (regle, visiteur), passages in list(self._passages.items()):
            if not passages or passages[-1] <= maintenant - max(d for _, d in self.regles[regle]):
                del self._passages[regle, visiteur]
        while len(self._passages) > VISITEURS_MAX:  # les plus anciens d'abord
            del self._passages[next(iter(self._passages))]


def visiteur(requete: Request) -> str:
    """Adresse du visiteur, donnée par Caddy (seul à pouvoir joindre l'API)."""
    brute = requete.headers.get("x-client-ip") or (requete.client.host if requete.client else "")
    try:
        ip = ipaddress.ip_address(brute)
    except ValueError:
        return brute[:64]
    # Un abonné IPv6 dispose de tout un /64 : il compte pour un seul visiteur.
    return str(ipaddress.ip_network(f"{ip}/64", strict=False)) if ip.version == 6 else str(ip)
