"""API FastAPI de l'assistant de premiers secours."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from functools import lru_cache
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .agent import Agent
from .config import DATA_DIR
from .interface import charger_interface
from .nlu.comprehension import Comprehension
from .nlu.mots_cles import Lexique
from .protocoles import charger_protocoles

@lru_cache
def agent() -> Agent:
    bibliotheque = charger_protocoles(DATA_DIR / "protocoles")
    comprehension = Comprehension(
        bibliotheque,
        Lexique.depuis_fichier(DATA_DIR / "lexique" / "scenarios.yaml"),
        Lexique.depuis_fichier(DATA_DIR / "lexique" / "reponses.yaml"),
    )
    return Agent(bibliotheque, comprehension, charger_interface(DATA_DIR / "interface.yaml"))


class Demande(BaseModel):
    session_id: str | None = Field(None, description="Absent au premier appel : une session est créée.")
    message: str | None = Field(None, max_length=500, description="Texte libre (ou transcription vocale).")
    bouton: str | None = Field(None, description="Valeur d'un bouton renvoyé par l'appel précédent.")
    langue: Literal["fr", "ar", "darija"] | None = Field(
        None, description="Force la langue des réponses ; sinon elle suit les messages."
    )


class JSONUtf8(JSONResponse):
    # Le charset explicite évite les accents et l'arabe mal affichés par certains clients (PowerShell 5.1).
    media_type = "application/json; charset=utf-8"


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Charge et valide les fiches au démarrage : une fiche invalide empêche l'API de démarrer.
    agent()
    yield


app = FastAPI(
    title="Emergency Agent — assistant de premiers secours",
    version="0.1.0",
    description="Guidage pas à pas à partir de fiches de protocole validées. "
    "Les consignes ne sont jamais générées par un modèle.",
    lifespan=lifespan,
    default_response_class=JSONUtf8,
)


@app.get("/health")
def health() -> dict:
    return {"statut": "ok", "protocoles": len(agent().bib.protocoles)}


@app.get("/protocoles")
def protocoles() -> list[dict]:
    return [
        {"id": p.id, "titre": p.titre.fr, "version": p.version, "statut": p.statut, "priorite": p.priorite}
        for p in agent().bib.par_priorite()
    ]


@app.post("/chat")
def chat(demande: Demande) -> dict:
    session_id = demande.session_id or str(uuid.uuid4())
    return agent().tour(session_id, demande.message, demande.bouton, demande.langue)
