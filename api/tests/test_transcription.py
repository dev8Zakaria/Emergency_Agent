"""Dictée : POST /transcrire, sans jamais appeler Gemini."""

import pytest
from fastapi.testclient import TestClient

from app.main import WAV_MAX, agent, app
from app.nlu.gemini import GeminiIndisponible

WAV = b"RIFF\x00\x00\x00\x00WAVEfmt " + b"\x00" * 100


class FauxService:
    def __init__(self, reponse):
        self.reponse = reponse
        self.recus = []

    def transcrire(self, wav, langue):
        self.recus.append((wav, langue))
        if isinstance(self.reponse, Exception):
            raise self.reponse
        return self.reponse


@pytest.fixture
def dicter(monkeypatch):
    client = TestClient(app)

    def envoyer(service, contenu=WAV, langue="darija"):
        monkeypatch.setattr(agent().comp, "llm", service)
        return client.post(f"/transcrire?langue={langue}", content=contenu, headers={"Content-Type": "audio/wav"})

    return envoyer


def test_la_phrase_dictee_est_rendue_en_texte(dicter):
    service = FauxService("ختي كينزف ليها الدم")
    r = dicter(service)
    assert r.status_code == 200 and r.json() == {"texte": "ختي كينزف ليها الدم"}
    assert service.recus == [(WAV, "darija")]


def test_texte_limite_a_la_taille_d_un_message(dicter):
    assert len(dicter(FauxService("a" * 2000)).json()["texte"]) == 500


@pytest.mark.parametrize("service", [None, FauxService(GeminiIndisponible("429"))])
def test_sans_service_l_application_invite_a_ecrire(dicter, service):
    assert dicter(service).status_code == 503


@pytest.mark.parametrize("contenu,statut", [(b"", 422), (b"pas un son" * 20, 422), (WAV + b"\x00" * WAV_MAX, 413)])
def test_enregistrement_refuse(dicter, contenu, statut):
    service = FauxService("non")
    assert dicter(service, contenu).status_code == statut
    assert service.recus == []
