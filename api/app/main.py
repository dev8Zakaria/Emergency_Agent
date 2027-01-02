"""API FastAPI de l'assistant de premiers secours."""

from __future__ import annotations

import logging
import threading
import time
import uuid
from contextlib import asynccontextmanager
from functools import lru_cache
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import bilan, config
from .agent import Agent
from .audio import Audio
from .config import DATA_DIR
from .interface import charger_interface
from .limites import Limites, visiteur
from .localisation import Localisation
from .nlu.comprehension import Comprehension, ia_permise
from .nlu.gemini import GeminiIndisponible
from .nlu.mots_cles import Lexique, LexiqueReponses
from .protocoles import Position, charger_protocoles
from .sessions import Sessions

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
for _nom in ("httpx", "httpx2", "httpcore"):
    logging.getLogger(_nom).setLevel(logging.WARNING)  # leurs journaux contiendraient les coordonnées GPS
log = logging.getLogger("secours")

Langue = Literal["fr", "ar", "darija"]
WAV_MAX = 600_000  # octets : un peu plus de 15 s en mono 16 kHz
MESSAGE_MAX = 500
CORPS_MAX = 1_000_000  # octets, toutes requêtes confondues (Caddy coupe aussi à cette taille)


def construire_comprehension(bibliotheque, ia: bool = True) -> Comprehension:
    index = llm = masquer = None
    if ia and config.CLE_GEMINI:
        from qdrant_client import QdrantClient

        from .nlu.gemini import Gemini
        from .nlu.masquage import Masqueur
        from .nlu.semantique import IndexSemantique

        llm = Gemini(config.CLE_GEMINI, config.MODELE_LLM, config.MODELE_EMBEDDING,
                     modele_secours=config.MODELE_LLM_SECOURS,
                     modeles_transcription=config.MODELES_TRANSCRIPTION)
        index = IndexSemantique(QdrantClient(url=config.QDRANT_URL, timeout=2), llm,
                                config.SEUIL_SIMILARITE, config.MARGE_SIMILARITE)
        masquer = Masqueur(DATA_DIR / "lexique" / "prenoms.yaml").masquer
    return Comprehension(
        bibliotheque,
        Lexique.depuis_fichier(DATA_DIR / "lexique" / "scenarios.yaml"),
        LexiqueReponses.depuis_fichier(DATA_DIR / "lexique" / "reponses.yaml"),
        index, llm, masquer,
    )


@lru_cache
def sessions() -> Sessions:
    return Sessions(config.BASE_SESSIONS, config.CONSERVATION_HEURES)


@lru_cache
def limites() -> Limites:
    return Limites()


@lru_cache
def localisation() -> Localisation:
    return Localisation()


@lru_cache
def agent() -> Agent:
    bibliotheque = charger_protocoles(DATA_DIR / "protocoles")
    interface = charger_interface(DATA_DIR / "interface.yaml")
    rangees = [pid for ids in interface.groupes.values() for pid in ids]
    if sorted(rangees) != sorted(bibliotheque.protocoles):
        raise ValueError("interface.yaml : chaque fiche doit être dans exactement un groupe")
    return Agent(
        bibliotheque, construire_comprehension(bibliotheque), interface,
        Audio(DATA_DIR / "audio"), sessions().checkpointer,
    )


def indexer(index) -> None:
    """Remplit Qdrant en arrière-plan ; l'application répond déjà pendant ce temps."""
    from .nlu.semantique import charger_exemples, charger_vecteurs

    dossier = DATA_DIR / "exemples"
    exemples = charger_exemples(dossier / "exemples.jsonl")
    vecteurs = charger_vecteurs(dossier / "vecteurs.json", index.encodeur)
    while True:
        try:
            log.info("index sémantique : %d exemples, %d ajoutés", len(exemples), index.synchroniser(exemples, vecteurs))
            return
        except Exception as e:  # Qdrant démarre parfois après l'API
            log.warning("index sémantique : nouvel essai dans 5 s (%s)", type(e).__name__)
            time.sleep(5)


class Etape(BaseModel):
    protocole: str
    etape: str


class HorsLigne(BaseModel):
    """Boutons appuyés pendant une coupure réseau, rejoués à la reconnexion."""

    depuis: Etape | None = None
    boutons: list[str] = Field(max_length=50)


class Demande(BaseModel):
    session_id: uuid.UUID | None = Field(None, description="Absent au premier appel : une session est créée.")
    message: str | None = Field(None, max_length=MESSAGE_MAX, description="Texte libre (ou transcription vocale).")
    bouton: str | None = Field(None, description="Valeur d'un bouton renvoyé par l'appel précédent.")
    langue: Langue | None = Field(None, description="Force la langue des réponses ; sinon elle suit les messages.")
    hors_ligne: HorsLigne | None = None


class PositionGPS(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    precision_m: float | None = Field(None, ge=0)
    langue: Langue = "fr"


class Age(BaseModel):
    age: Literal["bebe", "enfant", "adulte", "age"]


class JSONUtf8(JSONResponse):
    # Le charset explicite évite les accents et l'arabe mal affichés par certains clients (PowerShell 5.1).
    media_type = "application/json; charset=utf-8"


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Charge et valide les fiches au démarrage : une fiche invalide empêche l'API de démarrer.
    comprehension = agent().comp
    if comprehension.index:
        threading.Thread(target=indexer, args=(comprehension.index,), daemon=True).start()
    else:
        log.warning("pas de clé Gemini : compréhension par mots-clés et boutons seulement")
    yield


app = FastAPI(
    title="Emergency Agent — assistant de premiers secours",
    version="0.2.0",
    description="Guidage pas à pas à partir de fiches de protocole validées. "
    "Les consignes ne sont jamais générées par un modèle.",
    lifespan=lifespan,
    default_response_class=JSONUtf8,
)


@app.middleware("http")
async def limiter(requete: Request, suite):
    """Protège le serveur ; l'application continue alors avec ses fiches, comme sans réseau."""
    if requete.method in ("POST", "PUT") and not limites().autoriser("requetes", visiteur(requete)):
        return JSONUtf8({"detail": "trop de requêtes"}, 429, {"Retry-After": "60"})
    if int(requete.headers.get("content-length") or 0) > CORPS_MAX:  # refusé sans lire le corps
        return JSONUtf8({"detail": "requête trop grosse"}, 413)
    return await suite(requete)


@app.get("/health")
def health() -> dict:
    comp = agent().comp
    return {
        "statut": "ok",
        "protocoles": len(agent().bib.protocoles),
        "couches": {"mots_cles": True, "semantique": bool(comp.index and comp.index.pret), "llm": bool(comp.llm)},
    }


@app.get("/protocoles")
def protocoles() -> list[dict]:
    return [
        {"id": p.id, "titre": p.titre.fr, "version": p.version, "statut": p.statut, "priorite": p.priorite}
        for p in agent().bib.par_priorite()
    ]


@app.get("/contenu")
def contenu() -> dict:
    """Fiches et textes complets, gardés par l'application pour guider sans réseau (boutons seulement)."""
    a = agent()

    def audio(textes) -> dict:
        return {lg: a.audio.url(textes.en(lg), lg) for lg in ("fr", "ar", "darija")}

    return {
        "numeros_urgence": [n.model_dump() for n in a.ui.numeros_urgence],
        "accueil": {"texte": a.ui.messages["accueil"].model_dump(), "audio": audio(a.ui.messages["accueil"])},
        "boutons": {k: v.model_dump() for k, v in a.ui.boutons.items()},
        "groupes": a.ui.groupes,
        "protocoles": [{
            "id": p.id, "titre": p.titre.model_dump(), "version": p.version, "statut": p.statut,
            "sources": [s.model_dump() for s in p.sources], "debut": p.debut,
            "etapes": {eid: {
                "type": e.type, "pictogramme": e.pictogramme, "metronome": e.metronome, "telephone": e.telephone,
                "boutons": {r: b.model_dump() for r, b in e.boutons.items()},
                "texte": e.texte.model_dump(), "audio": audio(e.texte), "suite": e.suite,
            } for eid, e in p.etapes.items()},
        } for p in a.bib.par_priorite()],
    }


@app.post("/chat")
def chat(demande: Demande, requete: Request) -> dict:
    a = agent()
    qui = visiteur(requete)
    ia_permise.set(lambda: limites().autoriser("ia", qui))
    session_id = str(demande.session_id or uuid.uuid4())
    depuis, hors_ligne = None, demande.hors_ligne
    if hors_ligne and hors_ligne.depuis:
        depuis = Position(hors_ligne.depuis.protocole, hors_ligne.depuis.etape)
        if not a.bib.existe(depuis):  # fiche mise à jour pendant la coupure : on reprend là où en est le serveur
            depuis = hors_ligne = None
    sessions().toucher(session_id)
    for bouton in hors_ligne.boutons if hors_ligne else []:
        a.tour(session_id, None, bouton, demande.langue, depuis)
        depuis = None
    return a.tour(session_id, demande.message, demande.bouton, demande.langue, depuis)


@app.post("/transcrire")
async def transcrire(requete: Request, langue: Langue = "fr") -> dict:
    """Texte d'une phrase dictée (WAV). Le texte est ensuite envoyé à /chat comme un message écrit.

    L'audio reste en mémoire le temps de l'appel : ni enregistré, ni journalisé.
    """
    wav = b""
    async for morceau in requete.stream():
        wav += morceau
        if len(wav) > WAV_MAX:
            raise HTTPException(413, "enregistrement trop long")
    if len(wav) <= 44 or wav[:4] != b"RIFF" or wav[8:12] != b"WAVE":
        raise HTTPException(422, "un fichier WAV est attendu")
    service = agent().comp.llm
    if service is None:
        raise HTTPException(503, "transcription indisponible")
    if not limites().autoriser("voix", visiteur(requete)):
        raise HTTPException(429, "trop de phrases dictées", {"Retry-After": "60"})
    try:
        texte = await run_in_threadpool(service.transcrire, wav, langue)
    except GeminiIndisponible:
        raise HTTPException(503, "transcription indisponible") from None
    return {"texte": texte[:MESSAGE_MAX]}


def _session(session_id: uuid.UUID) -> dict:
    session = sessions().lire(str(session_id))
    if session is None:
        raise HTTPException(404, "session inconnue ou expirée")
    return session


@app.put("/sessions/{session_id}/position")
def noter_position(session_id: uuid.UUID, position: PositionGPS) -> dict:
    _session(session_id)
    sessions().noter_position(str(session_id), position.lat, position.lon, position.precision_m)
    return {"lat": position.lat, "lon": position.lon, "precision_m": position.precision_m,
            "repere": localisation().repere(position.lat, position.lon, position.langue)}


@app.put("/sessions/{session_id}/age", status_code=204)
def noter_age(session_id: uuid.UUID, choix: Age) -> Response:
    _session(session_id)
    sessions().noter_age(str(session_id), choix.age)
    return Response(status_code=204)


@app.get("/sessions/{session_id}/bilan")
def lire_bilan(session_id: uuid.UUID, langue: Langue | None = None) -> dict:
    """Bilan secouriste à lire au régulateur."""
    session = _session(session_id)
    a = agent()
    historique, langue_session = a.historique(str(session_id))
    langue = langue or langue_session
    repere = None
    if session["lat"] is not None:
        repere = localisation().repere(session["lat"], session["lon"], langue)
    return bilan.construire(a.bib, a.ui, session, historique, langue, repere, time.time())
