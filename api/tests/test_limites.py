"""Limitation de débit : elle retire l'IA ou le micro, jamais le guidage."""

import pytest
from fastapi.testclient import TestClient

from app import main
from app.limites import JOUR, MINUTE, Limites

LONG = "venez vite mon voisin saigne beaucoup de la jambe gauche depuis tout à l'heure"
WAV = b"RIFF\x00\x00\x00\x00WAVEfmt " + b"\x00" * 100


class FauxLLM:
    def __init__(self):
        self.appels = 0

    def classer(self, *_):
        self.appels += 1
        return "hemorragie"

    def transcrire(self, *_):
        self.appels += 1
        return "bonjour"


@pytest.fixture
def monde(monkeypatch):
    def preparer(**regles):
        limites = Limites({"requetes": ((100, MINUTE),), "ia": ((100, MINUTE),), "voix": ((100, MINUTE),), **regles})
        llm = FauxLLM()
        monkeypatch.setattr(main, "limites", lambda: limites)
        monkeypatch.setattr(main.agent().comp, "llm", llm)
        monkeypatch.setattr(main.agent().comp, "index", None)
        monkeypatch.setattr(main.agent().comp, "_masquer", lambda t: t)
        return TestClient(main.app), llm
    return preparer


def test_fenetre_glissante_par_minute_et_par_jour():
    heure = [0.0]
    lim = Limites({"ia": ((2, MINUTE), (3, JOUR))}, horloge=lambda: heure[0])
    assert [lim.autoriser("ia", "a") for _ in range(3)] == [True, True, False]
    assert lim.autoriser("ia", "b")  # chacun son compte
    heure[0] = 61
    assert [lim.autoriser("ia", "a") for _ in range(2)] == [True, False]  # 3 dans la journée
    heure[0] = JOUR + 1
    assert lim.autoriser("ia", "a")


def test_la_memoire_reste_bornee(monkeypatch):
    monkeypatch.setattr("app.limites.VISITEURS_MAX", 10)
    lim = Limites()
    for i in range(50):
        assert lim.autoriser("requetes", str(i))
    assert len(lim._passages) <= 11


def test_sans_ia_le_guidage_continue(monde):
    client, llm = monde(ia=((1, MINUTE),))
    for _ in range(3):
        r = client.post("/chat", json={"message": LONG, "langue": "fr"})
        assert r.status_code == 200 and r.json()["protocole"]["id"] == "hemorragie"
    assert llm.appels == 1  # ensuite : mots-clés
    assert r.json()["comprehension"]["couche"] == "mots_cles"


def test_les_boutons_ne_consomment_pas_d_ia(monde):
    client, llm = monde(ia=((0, MINUTE),))
    r = client.post("/chat", json={"bouton": "hemorragie", "langue": "fr"})
    assert r.json()["protocole"]["id"] == "hemorragie" and llm.appels == 0


def test_micro_limite(monde):
    client, _ = monde(voix=((1, MINUTE),))
    codes = [client.post("/transcrire", content=WAV, headers={"Content-Type": "audio/wav"}).status_code for _ in range(2)]
    assert codes == [200, 429]


def test_avalanche_refusee_par_visiteur(monde):
    client, _ = monde(requetes=((2, MINUTE),))
    def codes(ip, n):
        return [client.post("/chat", json={"langue": "fr"}, headers={"X-Client-IP": ip}).status_code for _ in range(n)]
    assert codes("203.0.113.5", 3) == [200, 200, 429]
    assert codes("203.0.113.6", 1) == [200]
    # même abonné IPv6, adresses différentes
    assert codes("2001:db8:1:2::1", 1) + codes("2001:db8:1:2::abcd", 2) == [200, 200, 429]
    assert client.get("/health", headers={"X-Client-IP": "203.0.113.5"}).status_code == 200


def test_corps_trop_gros_refuse_sans_etre_lu(monde):
    client, _ = monde()
    assert client.post("/chat", content=b"x" * 1_500_000).status_code == 413
