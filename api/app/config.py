import os
from pathlib import Path

# En local : <repo>/data ; dans Docker : /data (monté en lecture seule).
DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parents[2] / "data"))

LANGUES = ("fr", "ar", "darija")
