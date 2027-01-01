"""Repère connu autour d'une position GPS (Nominatim / OpenStreetMap, gratuit et sans clé).

Seules les coordonnées sont envoyées. Règles d'usage de Nominatim : une requête par
seconde au plus, résultats gardés en cache, mention d'OpenStreetMap dans l'interface.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import OrderedDict

import httpx

log = logging.getLogger("secours.localisation")

URL = "https://nominatim.openstreetmap.org/reverse"
AGENT = "assistant-premiers-secours/0.2 (projet etudiant)"
_TAILLE_CACHE = 2000


class Localisation:
    def __init__(self, transport: httpx.BaseTransport | None = None, delai: float = 4.0):
        self._http = httpx.Client(headers={"User-Agent": AGENT}, timeout=delai, transport=transport)
        self._cache: OrderedDict[tuple, str | None] = OrderedDict()
        self._verrou = threading.Lock()
        self._dernier = 0.0

    def repere(self, lat: float, lon: float, langue: str) -> str | None:
        """« Pharmacie Atlas, Rue Oued Ziz, Agdal, Rabat », ou None si le service ne répond pas."""
        langue = "fr" if langue == "fr" else "ar"
        cle = (round(lat, 4), round(lon, 4), langue)  # environ 10 mètres
        with self._verrou:  # une seule requête à la fois
            if cle in self._cache:
                self._cache.move_to_end(cle)
                return self._cache[cle]
            time.sleep(max(0.0, self._dernier + 1.0 - time.monotonic()))
            try:
                r = self._http.get(URL, params={
                    "format": "jsonv2", "lat": f"{lat:.5f}", "lon": f"{lon:.5f}",
                    "zoom": 18, "addressdetails": 1, "accept-language": "ar,fr" if langue == "ar" else "fr"})
                r.raise_for_status()
                texte = _composer(r.json(), langue)
            except (httpx.HTTPError, ValueError) as e:
                log.warning("Nominatim indisponible : %s", type(e).__name__)
                return None
            finally:
                self._dernier = time.monotonic()
            self._cache[cle] = texte
            if len(self._cache) > _TAILLE_CACHE:
                self._cache.popitem(last=False)
            return texte


def _composer(lieu: dict, langue: str) -> str | None:
    adresse = lieu.get("address") or {}

    def premier(*cles: str) -> str | None:
        return next((adresse[c] for c in cles if adresse.get(c)), None)

    parties = [
        lieu.get("name"),
        premier("road", "pedestrian", "footway", "path"),
        premier("neighbourhood", "quarter", "suburb", "city_district", "hamlet"),
        premier("city", "town", "village", "municipality", "county"),
    ]
    uniques = list(dict.fromkeys(p.strip() for p in parties if p and p.strip()))
    if langue == "ar":
        # Noms latins et arabes mélangés : chacun est isolé pour que la ponctuation reste à sa place.
        return "، ".join(f"\u2068{p}\u2069" for p in uniques) or None
    return ", ".join(uniques) or None
