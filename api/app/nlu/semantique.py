"""Couche 2 : similarité sémantique avec des phrases d'exemple étiquetées (Qdrant).

Les vecteurs des exemples sont calculés d'avance (python -m app.vectoriser) et chargés
dans Qdrant au démarrage. Un message est comparé à ses plus proches voisins ; la couche
ne répond que si les voisins sont proches ET d'accord entre eux. Sinon : couche 3 (LLM).
"""

from __future__ import annotations

import base64
import json
import logging
import uuid
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np
from qdrant_client import QdrantClient, models

log = logging.getLogger("secours.semantique")

AUTRE = "autre"  # exemples qui ne décrivent aucune urgence précise
LOT = 100


class Encodeur(Protocol):
    modele_embedding: str
    dimension: int

    def vecteurs(self, textes: list[str], delai: float | None = None) -> list[list[float]]: ...


@dataclass(frozen=True)
class Voisinage:
    label: str
    score: float  # similarité moyenne des meilleurs voisins de cette étiquette
    marge: float  # écart avec la deuxième étiquette
    exemple: str


def charger_exemples(fichier: Path) -> list[dict]:
    with fichier.open(encoding="utf-8") as f:
        return [json.loads(ligne) for ligne in f if ligne.strip()]


def charger_vecteurs(fichier: Path, encodeur: Encodeur) -> dict[str, list[float]]:
    """Vecteurs par phrase ; vide si le fichier vient d'un autre modèle."""
    if not fichier.exists():
        return {}
    donnees = json.loads(fichier.read_text(encoding="utf-8"))
    if (donnees["modele"], donnees["dimension"]) != (encodeur.modele_embedding, encodeur.dimension):
        return {}
    return {t: np.frombuffer(base64.b64decode(v), "<f2").astype(float).tolist()
            for t, v in donnees["vecteurs"].items()}


def enregistrer_vecteurs(fichier: Path, encodeur: Encodeur, vecteurs: dict[str, list[float]]) -> None:
    donnees = {
        "modele": encodeur.modele_embedding,
        "dimension": encodeur.dimension,
        # 16 bits suffisent pour comparer des directions et divisent la taille du fichier par quatre.
        "vecteurs": {t: base64.b64encode(np.asarray(v, "<f2").tobytes()).decode() for t, v in vecteurs.items()},
    }
    fichier.write_text(json.dumps(donnees, ensure_ascii=False, indent=0), encoding="utf-8")


class IndexSemantique:
    def __init__(self, client: QdrantClient, encodeur: Encodeur, seuil: float, marge: float, voisins: int = 3):
        self.client = client
        self.encodeur = encodeur
        self.seuil = seuil
        self.marge = marge
        self.voisins = voisins
        self.pret = False
        # Un changement de modèle crée une nouvelle collection : pas de vecteurs mélangés.
        self.collection = f"exemples_{encodeur.modele_embedding}_{encodeur.dimension}".replace(".", "_")

    # ------------------------------------------------------------- indexation
    def synchroniser(self, exemples: list[dict], vecteurs: dict[str, list[float]]) -> int:
        """Ajoute les exemples manquants, retire ceux qui ont disparu. Renvoie le nombre d'ajouts.

        Un exemple sans vecteur est ignoré : relancer python -m app.vectoriser.
        """
        sans_vecteur = sum(e["texte"] not in vecteurs for e in exemples)
        if sans_vecteur:
            log.warning("%d exemples sans vecteur : lancer « docker compose run --rm vecteurs »", sans_vecteur)
        exemples = [e for e in exemples if e["texte"] in vecteurs]
        if not exemples:
            return 0
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                self.collection,
                vectors_config=models.VectorParams(size=self.encodeur.dimension, distance=models.Distance.COSINE),
            )
        voulus = {self._id(e): e for e in exemples}
        presents: set[str] = set()
        suite = None
        while True:
            points, suite = self.client.scroll(self.collection, limit=1000, offset=suite,
                                               with_payload=False, with_vectors=False)
            presents |= {str(p.id) for p in points}
            if suite is None:
                break
        if perimes := presents - set(voulus):
            self.client.delete(self.collection, points_selector=models.PointIdsList(points=list(perimes)))
        nouveaux = [(i, e) for i, e in voulus.items() if i not in presents]
        for debut in range(0, len(nouveaux), LOT):
            lot = nouveaux[debut:debut + LOT]
            self.client.upsert(self.collection, points=[
                models.PointStruct(id=i, vector=vecteurs[e["texte"]], payload={
                    "label": e["attendu"] or AUTRE, "texte": e["texte"]})
                for i, e in lot
            ])
        self.pret = True
        return len(nouveaux)

    @staticmethod
    def _id(exemple: dict) -> str:
        cle = f"{exemple['attendu']}|{exemple['texte']}"
        return str(uuid.uuid5(uuid.NAMESPACE_URL, cle))

    # --------------------------------------------------------------- recherche
    def voisinage(self, texte: str) -> Voisinage | None:
        vecteur = self.encodeur.vecteurs([texte])[0]
        points = self.client.query_points(
            self.collection, query=vecteur, limit=30, with_payload=True).points
        par_label: dict[str, list] = defaultdict(list)
        for p in points:
            par_label[p.payload["label"]].append(p)
        if not par_label:
            return None
        scores = sorted(
            ((sum(p.score for p in ps[:self.voisins]) / self.voisins, label) for label, ps in par_label.items()),
            reverse=True,
        )
        score, label = scores[0]
        second = scores[1][0] if len(scores) > 1 else 0.0
        return Voisinage(label, score, score - second, par_label[label][0].payload["texte"])

    def est_sur(self, v: Voisinage | None) -> bool:
        return v is not None and v.label != AUTRE and v.score >= self.seuil and v.marge >= self.marge
