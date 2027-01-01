"""Sessions SQLite, position, bilan et reprise après coupure réseau."""

import logging
import sqlite3
import uuid

import httpx
import pytest

from app import main
from app.agent import Agent
from app.localisation import Localisation, _composer
from app.protocoles import REPONSES_PAR_TYPE
from app.sessions import Sessions

LIEU = {"name": "Pharmacie Test", "address": {"road": "Rue des Essais", "suburb": "Agdal", "city": "Rabat"}}


@pytest.fixture(autouse=True)
def nominatim(monkeypatch):
    requetes = []

    def repondre(r):
        requetes.append(r)
        return httpx.Response(200, json=LIEU)

    service = Localisation(httpx.MockTransport(repondre))
    monkeypatch.setattr(main, "localisation", lambda: service)
    return requetes


def chat(client, session=None, **champs):
    r = client.post("/chat", json={"session_id": session, **champs})
    assert r.status_code == 200, r.text
    return r.json()


def champs(bilan):
    return {ligne["champ"]: ligne["valeurs"] for ligne in bilan["lignes"]}


# ------------------------------------------------------------------- sessions
def test_aucun_texte_de_l_utilisateur_dans_la_base(ag, tmp_path):
    base = str(tmp_path / "s.db")
    s = Sessions(base, 24)
    a = Agent(ag.bib, ag.comp, ag.ui, checkpointer=s.checkpointer)
    a.tour("t1", "il saigne beaucoup rue Zellige", None, None)
    a.tour("t1", "banane violette", None, None)
    contenu = b"".join(f.read_bytes() for f in tmp_path.iterdir())
    assert b"hemorragie" in contenu
    assert b"Zellige" not in contenu and b"banane" not in contenu and b"violette" not in contenu


def test_la_session_survit_a_un_redemarrage(ag, tmp_path):
    base = str(tmp_path / "s.db")
    Agent(ag.bib, ag.comp, ag.ui, checkpointer=Sessions(base, 24).checkpointer).tour("t1", None, "avc", "fr")
    r = Agent(ag.bib, ag.comp, ag.ui, checkpointer=Sessions(base, 24).checkpointer).tour("t1", None, "non", None)
    assert (r["protocole"]["id"], r["etape"]["id"]) == ("avc", "doute")


def test_effacement_apres_24_heures(ag, tmp_path):
    base = str(tmp_path / "s.db")
    s = Sessions(base, 24)
    s.toucher("vieille", maintenant=1_000.0)
    Agent(ag.bib, ag.comp, ag.ui, checkpointer=s.checkpointer).tour("vieille", None, "avc", "fr")
    s.toucher("neuve", maintenant=1_000.0 + 25 * 3600)
    assert s.lire("vieille") is None and s.lire("neuve")
    db = sqlite3.connect(base)
    assert db.execute("SELECT count(*) FROM checkpoints WHERE thread_id = 'vieille'").fetchone() == (0,)


def test_session_inconnue(client):
    assert client.get(f"/sessions/{uuid.uuid4()}/bilan").status_code == 404
    assert client.get("/sessions/nimporte/bilan").status_code == 422


# --------------------------------------------------------------- localisation
def test_position_et_repere(client, nominatim, caplog):
    s = chat(client)["session_id"]
    with caplog.at_level(logging.INFO):
        r = client.put(f"/sessions/{s}/position", json={"lat": 34.00123, "lon": -6.85123, "precision_m": 9})
    assert r.json()["repere"] == "Pharmacie Test, Rue des Essais, Agdal, Rabat"
    client.put(f"/sessions/{s}/position", json={"lat": 34.00123, "lon": -6.85123})
    assert len(nominatim) == 1  # en cache
    assert s not in str(nominatim[0].url)
    assert "34.00" not in caplog.text  # la position n'est pas journalisée


def test_position_invalide(client):
    s = chat(client)["session_id"]
    assert client.put(f"/sessions/{s}/position", json={"lat": 200, "lon": 0}).status_code == 422


def test_nominatim_en_panne():
    service = Localisation(httpx.MockTransport(lambda _: httpx.Response(503)))
    assert service.repere(34.0, -6.8, "fr") is None


def test_repere_sans_doublon():
    lieu = {"name": "Rabat", "address": {"city": "Rabat", "suburb": "حسان"}}
    assert _composer(lieu, "ar") == "\u2068Rabat\u2069، \u2068حسان\u2069"
    assert _composer({}, "fr") is None


# ---------------------------------------------------------------------- bilan
def test_bilan_complet_apres_aggravation(client):
    s = chat(client, message="راه كينزف بزاف", langue="darija")["session_id"]
    client.put(f"/sessions/{s}/position", json={"lat": 34.0, "lon": -6.85})
    for b in ("fait", "fait", "non"):
        chat(client, s, bouton=b)
    chat(client, s, message="ما بقاش كيتنفس")
    assert client.put(f"/sessions/{s}/age", json={"age": "adulte"}).status_code == 204

    bilan = client.get(f"/sessions/{s}/bilan?langue=fr").json()
    c = champs(bilan)
    assert c["situation"] == ["Hémorragie externe → Arrêt cardiaque"]
    assert c["respiration"] == ["Il ne respire pas normalement"]
    assert c["conscience"] == ["Pas encore vérifié"]
    assert c["age"] == ["Adulte"]
    assert "Pharmacie Test" in c["lieu"][0] and "GPS 34.00000" in c["lieu"][0]
    assert any(g.startswith("Compression de la plaie (") for g in c["gestes"])
    assert any(g.startswith("Secours appelés") for g in c["gestes"])
    assert "Respiration : Il ne respire pas normalement" in bilan["texte"]


def test_bilan_massage_en_cours_et_langue_de_la_session(client):
    s = chat(client, bouton="arret_cardiaque", langue="ar")["session_id"]
    for b in ("fait", "non"):
        chat(client, s, bouton=b)
    c = champs(client.get(f"/sessions/{s}/bilan").json())
    assert c["conscience"] == ["لا يستجيب"]
    assert any("تدليك القلب (مستمر منذ" in g for g in c["gestes"])


def test_bilan_garde_le_geste_en_cours_quand_l_etat_s_aggrave(client):
    s = chat(client, bouton="etouffement", langue="fr")["session_id"]
    chat(client, s, bouton="non")
    chat(client, s, bouton="aggravation")
    c = champs(client.get(f"/sessions/{s}/bilan").json())
    assert any(g.startswith("Claques dans le dos (") for g in c["gestes"])
    assert c["respiration"] == ["Il ne respire pas normalement"]


def test_bilan_vide_au_debut(client):
    s = chat(client, langue="fr")["session_id"]
    c = champs(client.get(f"/sessions/{s}/bilan").json())
    assert c["situation"] == c["conscience"] == c["lieu"] == ["Pas encore vérifié"]
    assert "gestes" not in c


def test_chaque_fiche_renseigne_le_bilan_et_un_pictogramme(ag):
    for p in ag.bib.par_priorite():
        for eid, e in p.etapes.items():
            assert e.pictogramme, f"{p.id}.{eid}"
            assert set(e.reponses) <= set(REPONSES_PAR_TYPE[e.type])
            if e.type == "consigne":
                assert e.geste, f"{p.id}.{eid}"


# ---------------------------------------------------------------- phrases liées à la question
def test_il_bouge_pas_ne_repond_pas_a_la_question_sur_l_avc(client):
    """À « Un bras retombe-t-il ? », « il bouge pas » ne veut pas dire non."""
    s = chat(client, bouton="avc")["session_id"]
    r = chat(client, s, message="il bouge pas")
    assert (r["action"], r["etape"]["id"]) == ("clarifier", "signes")


@pytest.mark.parametrize(("message", "etape"), [
    ("c'est sorti", "fin_ok"), ("خرجات", "fin_ok"), ("ما خرجاتش", "compressions_abdominales"),
    ("toujours bloqué", "compressions_abdominales"),
])
def test_c_est_sorti(client, message, etape):
    s = chat(client, bouton="etouffement")["session_id"]
    chat(client, s, bouton="non")
    assert chat(client, s, message=message)["etape"]["id"] == etape


@pytest.mark.parametrize("message", ["il respire mal", "elle respire bizarrement", "كيتنفس بزز", "kaytnfs bzez"])
def test_respirer_mal_n_est_pas_respirer_normalement(client, message):
    s = chat(client, bouton="inconscience")["session_id"]
    chat(client, s, bouton="fait")
    chat(client, s, bouton="fait")
    r = chat(client, s, message=message)
    assert (r["protocole"]["id"], r["etape"]["id"]) == ("arret_cardiaque", "compressions")


# ------------------------------------------------------- application mobile
def test_changer_de_situation_en_cours_de_guidage(client):
    s = chat(client, bouton="brulure")["session_id"]
    r = chat(client, s, bouton="etouffement")
    assert (r["action"], r["protocole"]["id"]) == ("demarrer", "etouffement")


def test_contenu_pour_le_mode_hors_ligne(client, ag):
    c = client.get("/contenu").json()
    assert [p["id"] for p in c["protocoles"]] == [p.id for p in ag.bib.par_priorite()]
    assert c["groupes"]["poison"][0] == "intoxication"
    assert c["protocoles"][next(i for i, p in enumerate(c["protocoles"]) if p["id"] == "intoxication")]["etapes"]["appel"]["telephone"] == "0801000180"
    fiches = {p["id"]: p for p in c["protocoles"]}
    assert fiches["arret_cardiaque"]["etapes"]["verifier"]["suite"]["non"] == "compressions"


def test_reprise_apres_coupure(client):
    """Les boutons appuyés sans réseau sont rejoués depuis l'étape affichée, pas celle du serveur."""
    s = chat(client, bouton="arret_cardiaque")["session_id"]
    chat(client, s, bouton="fait")  # reçu par le serveur, mais la réponse s'est perdue
    r = chat(client, s, bouton="fait", hors_ligne={
        "depuis": {"protocole": "arret_cardiaque", "etape": "appel"}, "boutons": ["fait", "non"]})
    assert r["etape"]["id"] == "continuer"
    c = champs(client.get(f"/sessions/{s}/bilan?langue=fr").json())
    assert c["respiration"] == ["Il ne respire pas normalement"]


def test_reprise_depuis_l_accueil(client):
    r = chat(client, hors_ligne={"depuis": None, "boutons": ["hemorragie", "fait"]})
    assert r["etape"]["id"] == "appeler"


def test_reprise_sans_bouton_garde_l_etape_affichee(client):
    s = chat(client, bouton="avc")["session_id"]
    chat(client, s, bouton="non")
    r = chat(client, s, langue="ar", hors_ligne={"depuis": {"protocole": "avc", "etape": "signes"}, "boutons": []})
    assert r["etape"]["id"] == "signes"
    assert chat(client, s, bouton="non")["etape"]["id"] == "doute"


def test_reprise_depuis_une_etape_inconnue(client):
    r = client.post("/chat", json={"hors_ligne": {"depuis": {"protocole": "avc", "etape": "x"}, "boutons": ["oui"]}})
    assert r.status_code == 200 and r.json()["etape"] is None


def test_etape_retiree_d_une_fiche_pendant_la_session(client, ag, monkeypatch):
    """Mise à jour des fiches pendant une urgence : retour à l'accueil, jamais d'erreur."""
    s = chat(client, bouton="avc", langue="fr")["session_id"]
    chat(client, s, bouton="non")
    for p in (ag.bib, main.agent().bib):
        etapes = {k: v for k, v in p.protocole("avc").etapes.items() if k != "doute"}
        monkeypatch.setattr(p.protocole("avc"), "etapes", etapes)
    r = chat(client, s)
    assert r["etape"] is None and len(r["boutons"]) == 21
    assert client.get(f"/sessions/{s}/bilan").status_code == 200
    assert chat(client, s, message="il ne respire plus")["etape"]["id"] == "appel_secours"


def test_la_darija_est_lue_en_darija(client, ag, tmp_path, monkeypatch):
    from app.audio import Audio, nom_fichier

    texte = ag.bib.protocole("avc").etapes["signes"].texte.darija
    fichier = tmp_path / "darija" / nom_fichier(texte, "darija")
    fichier.parent.mkdir()
    fichier.touch()
    monkeypatch.setattr(main.agent(), "audio", Audio(tmp_path))
    ligne = chat(client, bouton="avc", langue="darija")["lignes"][0]
    assert ligne == {"texte": texte, "langue": "darija", "audio": f"/audio/darija/{fichier.name}"}


def test_bilan_d_une_session_reprise_sans_son_debut(client):
    """Le serveur a perdu la session pendant la coupure : l'application indique seulement où elle en est."""
    r = client.post("/chat", json={"langue": "fr", "hors_ligne": {
        "depuis": {"protocole": "hemorragie", "etape": "comprimer"}, "boutons": []}}).json()
    assert r["etape"]["id"] == "comprimer"
    b = client.get(f"/sessions/{r['session_id']}/bilan").json()
    valeurs = {x["champ"]: x["valeurs"] for x in b["lignes"]}
    assert valeurs["situation"] == [r["protocole"]["titre"]]
    assert "en cours" in valeurs["gestes"][0]
