"""Client minimal de l'API Gemini : embeddings (couche 2), classification (couche 3) et transcription.

Règles :
- le modèle ne renvoie que l'étiquette d'une liste fermée, vérifiée par Pydantic ;
- le texte est masqué (voir masquage.py) avant d'arriver ici ; la voix, elle, ne peut pas l'être :
  c'est écrit en bas de l'accueil, et l'audio n'est ni gardé ni journalisé ;
- toute panne (réseau, quota, délai) lève GeminiIndisponible, et le service est mis en
  pause quelques secondes : le guidage continue aussitôt avec les mots-clés et les boutons ;
- si le LLM principal n'a plus de quota, un second modèle (quota séparé) prend le relais.
"""

from __future__ import annotations

import base64
import json
import logging
import time
from typing import Literal

import httpx
from pydantic import ValidationError, create_model

log = logging.getLogger("secours.gemini")

URL = "https://generativelanguage.googleapis.com/v1beta/"
INCOMPRIS = "incompris"
PAUSE_APRES_PANNE = 20.0  # secondes sans nouvel appel après un échec
CONSIGNE_TRANSCRIPTION = {
    "fr": "La personne parle français, parfois mêlé de darija.",
    "ar": "La personne parle arabe. Écris en lettres arabes.",
    "darija": "La personne parle darija marocaine, parfois mêlée de français. Écris la darija en lettres arabes, "
              "telle qu'elle est dite, sans la traduire en arabe standard.",
}
PART_PAR_MODELE = 0.6  # du temps restant : un modèle lent laisse toujours une chance au suivant
DELAI_MINIMUM = 0.7  # en dessous, inutile d'essayer le second modèle


class GeminiIndisponible(Exception):
    """Le service n'a pas répondu correctement : continuer sans lui."""


class Gemini:
    def __init__(self, cle: str, modele_llm: str, modele_embedding: str, dimension: int = 768,
                 delai_llm: float = 2.5, delai_embedding: float = 1.5,
                 transport: httpx.BaseTransport | None = None, modele_secours: str | None = None,
                 modeles_transcription: tuple[str, ...] = (), delai_transcription: float = 12.0):
        self.modeles_llm = [m for m in (modele_llm, modele_secours) if m]
        self.modeles_transcription = modeles_transcription
        self.delai_transcription = delai_transcription
        self.modele_embedding = modele_embedding
        self.dimension = dimension
        self.delai_llm = delai_llm
        self.delai_embedding = delai_embedding
        self._pause: dict[str, float] = {}
        self._http = httpx.Client(base_url=URL, headers={"x-goog-api-key": cle}, transport=transport)

    # -------------------------------------------------------------- embeddings
    def vecteurs(self, textes: list[str], delai: float | None = None) -> list[list[float]]:
        corps = {"requests": [{
            "model": f"models/{self.modele_embedding}",
            "content": {"parts": [{"text": t}]},
            "taskType": "SEMANTIC_SIMILARITY",
            "outputDimensionality": self.dimension,
        } for t in textes]}
        donnees = self._appeler("embedding", f"models/{self.modele_embedding}:batchEmbedContents", corps,
                                delai or self.delai_embedding)
        try:
            vecteurs = [e["values"] for e in donnees["embeddings"]]
        except (KeyError, TypeError) as e:
            raise GeminiIndisponible("réponse d'embedding inattendue") from e
        if len(vecteurs) != len(textes):
            raise GeminiIndisponible("nombre de vecteurs inattendu")
        return vecteurs

    # ---------------------------------------------------------- classification
    def classer(self, consigne: str, texte: str, etiquettes: list[str]) -> str | None:
        """L'étiquette choisie, ou None si le modèle ne comprend pas ou sort de la liste."""
        autorisees = [*etiquettes, INCOMPRIS]
        corps = {
            "systemInstruction": {"parts": [{"text": consigne}]},
            "contents": [{"role": "user", "parts": [{"text": json.dumps({"message": texte}, ensure_ascii=False)}]}],
            "generationConfig": {
                "temperature": 0,
                "responseMimeType": "application/json",
                "responseSchema": {
                    "type": "OBJECT",
                    "properties": {"etiquette": {"type": "STRING", "enum": autorisees}},
                    "required": ["etiquette"],
                },
            },
        }
        donnees = self._generer(corps, self.modeles_llm, self.delai_llm)
        schema = create_model("SortieLLM", etiquette=(Literal[tuple(autorisees)], ...))
        try:
            brut = donnees["candidates"][0]["content"]["parts"][-1]["text"]
            etiquette = schema.model_validate_json(brut).etiquette
        except (KeyError, IndexError, TypeError, ValidationError):
            log.warning("sortie du LLM rejetée")  # jamais le contenu : il peut citer l'utilisateur
            return None
        return None if etiquette == INCOMPRIS else etiquette

    # ----------------------------------------------------------- transcription
    def transcrire(self, wav: bytes, langue: str) -> str:
        """Ce que dit l'enregistrement, mot pour mot ; vide si personne ne parle."""
        corps = {
            "contents": [{"role": "user", "parts": [
                {"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(wav).decode()}},
                {"text": "Transcris cet audio mot pour mot, sans rien ajouter, traduire ni répondre. "
                         f"{CONSIGNE_TRANSCRIPTION[langue]} Si personne ne parle, réponds par un texte vide."},
            ]}],
            "generationConfig": {"temperature": 0},
        }
        donnees = self._generer(corps, self.modeles_transcription, self.delai_transcription)
        try:
            parties = donnees["candidates"][0].get("content", {}).get("parts", [])
            texte = " ".join("".join(p.get("text", "") for p in parties).split())
            return texte if any(c.isalpha() for c in texte) else ""  # « 00:00 » : du bruit, pas une phrase
        except (KeyError, IndexError, TypeError, AttributeError) as e:
            raise GeminiIndisponible("transcription inattendue") from e

    def _generer(self, corps: dict, modeles: list[str] | tuple[str, ...], delai: float) -> dict:
        """Premier modèle disponible, sans jamais dépasser le délai total."""
        fin = time.monotonic() + delai
        erreur = GeminiIndisponible("aucun modèle")
        for i, modele in enumerate(modeles, 1):
            restant = fin - time.monotonic()
            if restant < DELAI_MINIMUM:
                break
            try:
                return self._appeler(modele, f"models/{modele}:generateContent", corps,
                                     restant if i == len(modeles) else restant * PART_PAR_MODELE)
            except GeminiIndisponible as e:
                erreur = e
        raise erreur

    # ----------------------------------------------------------------- réseau
    def _appeler(self, service: str, chemin: str, corps: dict, delai: float) -> dict:
        if time.monotonic() < self._pause.get(service, 0):
            raise GeminiIndisponible(f"{service} en pause")
        try:
            r = self._http.post(chemin, json=corps, timeout=delai)
            r.raise_for_status()
            return r.json()
        except (httpx.HTTPError, ValueError) as e:
            self._pause[service] = time.monotonic() + PAUSE_APRES_PANNE
            code = e.response.status_code if isinstance(e, httpx.HTTPStatusError) else type(e).__name__
            log.warning("Gemini indisponible (%s) : %s", service, code)
            raise GeminiIndisponible(str(code)) from e
