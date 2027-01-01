"""Sessions en SQLite : état LangGraph, heure de début, position et âge approximatif.

Aucun texte écrit par l'utilisateur n'est enregistré. Tout est effacé après 24 heures.
"""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    debut REAL NOT NULL,
    dernier REAL NOT NULL,
    lat REAL, lon REAL, precision_m REAL,
    age TEXT
)"""
_INTERVALLE_PURGE = 600.0


class Sessions:
    def __init__(self, base: str, conservation_heures: float):
        if base != ":memory:":
            Path(base).parent.mkdir(parents=True, exist_ok=True)
        self.conservation = conservation_heures * 3600
        self.checkpointer = SqliteSaver(sqlite3.connect(base, check_same_thread=False))
        self.checkpointer.setup()
        self._db = sqlite3.connect(base, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute(_SCHEMA)
        self._db.commit()
        self._verrou = threading.Lock()
        self._derniere_purge = 0.0

    def toucher(self, session_id: str, maintenant: float | None = None) -> None:
        """Crée la session si besoin et note l'heure d'activité."""
        t = maintenant or time.time()
        with self._verrou, self._db:
            self._db.execute(
                "INSERT INTO sessions (id, debut, dernier) VALUES (?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET dernier = excluded.dernier", (session_id, t, t))
        if t - self._derniere_purge > _INTERVALLE_PURGE:
            self._derniere_purge = t
            self.purger(t)

    def lire(self, session_id: str) -> dict | None:
        with self._verrou:
            ligne = self._db.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        return dict(ligne) if ligne else None

    def noter_position(self, session_id: str, lat: float, lon: float, precision_m: float | None) -> None:
        with self._verrou, self._db:
            self._db.execute("UPDATE sessions SET lat = ?, lon = ?, precision_m = ? WHERE id = ?",
                             (lat, lon, precision_m, session_id))

    def noter_age(self, session_id: str, age: str) -> None:
        with self._verrou, self._db:
            self._db.execute("UPDATE sessions SET age = ? WHERE id = ?", (age, session_id))

    def purger(self, maintenant: float | None = None) -> int:
        limite = (maintenant or time.time()) - self.conservation
        with self._verrou, self._db:
            anciennes = [r["id"] for r in self._db.execute("SELECT id FROM sessions WHERE dernier < ?", (limite,))]
            self._db.executemany("DELETE FROM sessions WHERE id = ?", [(i,) for i in anciennes])
        for i in anciennes:
            self.checkpointer.delete_thread(i)
        return len(anciennes)
