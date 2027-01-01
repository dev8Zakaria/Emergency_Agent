import os
from pathlib import Path

# En local : <repo>/data ; dans Docker : /data (monté en lecture seule).
DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parents[2] / "data"))

LANGUES = ("fr", "ar", "darija")

# Compréhension par IA (couches 2 et 3). Sans clé, l'application fonctionne avec les mots-clés et les boutons.
CLE_GEMINI = os.environ.get("GOOGLE_API_KEY", "").strip()
MODELE_LLM = os.environ.get("GEMINI_LLM", "gemini-3.5-flash-lite")
MODELE_LLM_SECOURS = os.environ.get("GEMINI_LLM_SECOURS", "gemini-3.1-flash-lite")  # quota séparé
# Voix du témoin, dans l'ordre d'essai. Quotas séparés : 300 et 25 phrases par jour, puis ceux des LLM (500 chacun).
MODELES_TRANSCRIPTION = ("gemini-transcribe-1", "gemini-3.5-transcribe", "gemini-3.1-flash-lite", "gemini-3.5-flash-lite")
MODELE_EMBEDDING = os.environ.get("GEMINI_EMBEDDING", "gemini-embedding-001")
QDRANT_URL = os.environ.get("QDRANT_URL", "http://qdrant:6333")
# Seuils de la couche 2, calibrés sur data/eval/eval_set.jsonl (python -m app.evaluation --calibrer).
SEUIL_SIMILARITE = 0.75
MARGE_SIMILARITE = 0.02

# Sessions : état de la conversation et position, effacés après ce délai (loi 09-08).
BASE_SESSIONS = os.environ.get("BASE_SESSIONS", ":memory:")
CONSERVATION_HEURES = 24
FUSEAU = "Africa/Casablanca"
