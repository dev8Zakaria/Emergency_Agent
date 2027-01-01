"""Couches 2 et 3 avec de faux services : liste fermée, repli et masquage (BNF-01, 02, 04)."""

import json

import httpx
import pytest
from qdrant_client import QdrantClient

from app.nlu.comprehension import Comprehension
from app.nlu.gemini import Gemini, GeminiIndisponible
from app.nlu.semantique import IndexSemantique, charger_vecteurs, enregistrer_vecteurs

LONG = "euh alors euh comment vous dire cela monsieur attendez"


class FauxLLM:
    def __init__(self, reponse=None, panne=False):
        self.reponse, self.panne, self.appels = reponse, panne, []

    def classer(self, consigne, texte, etiquettes):
        self.appels.append((consigne, texte, etiquettes))
        if self.panne:
            raise GeminiIndisponible("503")
        return self.reponse


class FauxEncodeur:
    """Un axe par mot connu : deux phrases se ressemblent si elles partagent ces mots."""

    modele_embedding, dimension = "faux", 4
    MOTS = ("piquant", "bleu", "fatigue")
    panne = False

    def vecteurs(self, textes, delai=None):
        if self.panne:
            raise GeminiIndisponible("429")
        return [[*(float(m in t) for m in self.MOTS), 0.05] for t in textes]


def comprehension(ag, llm=None, index=None, masquer=lambda t: t):
    return Comprehension(ag.bib, ag.comp.scenarios, ag.comp.reponses, index, llm, masquer)


@pytest.fixture
def index():
    encodeur = FauxEncodeur()
    i = IndexSemantique(QdrantClient(":memory:"), encodeur, seuil=0.75, marge=0.02)
    exemples = [{"attendu": a, "texte": f"{mot} {n}"}
                for a, mot in (("brulure", "piquant"), ("avc", "bleu"), (None, "fatigue")) for n in range(3)]
    textes = [e["texte"] for e in exemples]
    vecteurs = dict(zip(textes, encodeur.vecteurs(textes)))
    assert i.synchroniser(exemples, vecteurs) == 9
    assert i.synchroniser(exemples, vecteurs) == 0  # rien à refaire au redémarrage
    assert i.synchroniser(exemples[3:], vecteurs) == 0  # et les exemples retirés disparaissent
    assert i.client.count(i.collection).count == 6
    i.synchroniser(exemples, vecteurs)
    return i


# ------------------------------------------------------------------- couche 3
def test_message_court_et_connu_sans_llm(ag):
    llm = FauxLLM("avc")
    assert comprehension(ag, llm).analyser_scenario("il ne respire plus").label == "arret_cardiaque"
    assert llm.appels == []


def test_llm_si_les_mots_cles_ne_trouvent_rien(ag):
    r = comprehension(ag, FauxLLM("brulure")).analyser_scenario(LONG)
    assert (r.label, r.couche) == ("brulure", "llm")


def test_llm_tranche_un_message_long_ambigu(ag):
    message = "il ne répond pas du tout et son cœur bat plus je crois"
    assert ag.comp.scenario(message).label == "inconscience"
    assert comprehension(ag, FauxLLM("arret_cardiaque")).analyser_scenario(message).label == "arret_cardiaque"


def test_llm_en_panne_les_mots_cles_continuent(ag):
    c = comprehension(ag, FauxLLM(panne=True))
    assert c.analyser_scenario("vite venez mon voisin saigne beaucoup de la jambe").label == "hemorragie"
    assert c.analyser_scenario(LONG) is None  # -> question fixe de clarification et boutons


def test_etiquette_hors_liste_refusee(ag):
    assert comprehension(ag, FauxLLM("donnez de l'aspirine")).analyser_scenario(LONG) is None


def test_llm_recoit_la_question_et_les_seules_etiquettes_possibles(ag):
    llm = FauxLLM("non")
    p = ag.bib.protocole("hemorragie")
    reponse, aggravation = comprehension(ag, llm).analyser_tour(LONG, p, p.etapes["saigne_encore"])
    assert (reponse.label, aggravation) == ("non", None)
    consigne, _, etiquettes = llm.appels[0]
    assert p.etapes["saigne_encore"].texte.fr in consigne
    assert etiquettes == ["oui", "non", "ne_sait_pas", "arret_cardiaque"]  # seul scénario plus grave


def test_aggravation_detectee_par_le_llm(ag):
    p = ag.bib.protocole("brulure")
    reponse, aggravation = comprehension(ag, FauxLLM("arret_cardiaque")).analyser_tour(LONG, p, p.etapes["refroidir"])
    assert reponse is None and aggravation.label == "arret_cardiaque"


def test_le_texte_envoye_est_masque(ag):
    llm = FauxLLM("brulure")
    comprehension(ag, llm, masquer=lambda t: t.replace("Dupont", "<NOM>")).analyser_scenario(LONG + " Dupont")
    assert "Dupont" not in llm.appels[0][1] and "<NOM>" in llm.appels[0][1]


def test_masquage_en_panne_rien_n_est_envoye(ag):
    def casse(_):
        raise RuntimeError

    llm = FauxLLM("brulure")
    assert comprehension(ag, llm, masquer=casse).analyser_scenario(LONG) is None
    assert llm.appels == []


def test_masquage_obligatoire(ag):
    with pytest.raises(ValueError, match="masquage"):
        Comprehension(ag.bib, ag.comp.scenarios, ag.comp.reponses, llm=FauxLLM())


# ------------------------------------------------------------------- couche 2
def test_semantique_d_accord_avec_les_mots_cles_evite_le_llm(ag, index):
    llm = FauxLLM("avc")
    r = comprehension(ag, llm, index).analyser_scenario("la brûlure devient piquante, piquant partout")
    assert (r.label, r.couche) == ("brulure", "semantique")
    assert llm.appels == []


def test_semantique_seule_le_llm_decide_ou_elle_le_remplace_en_panne(ag, index):
    message = "ça devient piquant partout"
    r = comprehension(ag, FauxLLM("avc"), index).analyser_scenario(message)
    assert (r.label, r.couche) == ("avc", "llm")
    r = comprehension(ag, FauxLLM(panne=True), index).analyser_scenario(message)
    assert (r.label, r.couche) == ("brulure", "semantique")


def test_semantique_hesite_ou_aucune_urgence(ag, index):
    llm = FauxLLM("avc")
    c = comprehension(ag, llm, index)
    assert c.analyser_scenario("piquant et bleu").couche == "llm"
    assert c.analyser_scenario("grande fatigue").couche == "llm"
    assert len(llm.appels) == 2


def test_semantique_en_panne(ag, index):
    index.encodeur.panne = True
    assert comprehension(ag, FauxLLM("avc"), index).analyser_scenario("piquant").couche == "llm"
    assert comprehension(ag, None, index).analyser_scenario("piquant") is None


def test_vecteurs_enregistres_et_relus(tmp_path):
    e = FauxEncodeur()
    enregistrer_vecteurs(tmp_path / "v.json", e, {"a": [0.5, 0.25, 0.0, 1.0]})
    assert charger_vecteurs(tmp_path / "v.json", e) == {"a": [0.5, 0.25, 0.0, 1.0]}
    autre = FauxEncodeur()
    autre.modele_embedding = "autre"
    assert charger_vecteurs(tmp_path / "v.json", autre) == {}  # jamais de vecteurs d'un autre modèle


# -------------------------------------------------------------- client Gemini
def client_gemini(reponse):
    appels = []

    def transport(requete):
        appels.append(requete)
        return reponse(requete)

    return Gemini("cle", "llm", "emb", transport=httpx.MockTransport(transport)), appels


def sortie_llm(texte):
    return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": texte}]}}]})


@pytest.mark.parametrize("texte,attendu", [
    (json.dumps({"etiquette": "oui"}), "oui"),
    (json.dumps({"etiquette": "incompris"}), None),
    (json.dumps({"etiquette": "Faites un garrot"}), None),
    ("Bonjour, voici la réponse : oui", None),
    ("", None),
])
def test_sortie_validee_par_pydantic(texte, attendu):
    gemini, _ = client_gemini(lambda _: sortie_llm(texte))
    assert gemini.classer("consigne", "message", ["oui", "non"]) == attendu


def test_panne_puis_pause_sans_nouvel_appel():
    gemini, appels = client_gemini(lambda _: httpx.Response(429))
    for _ in range(3):
        with pytest.raises(GeminiIndisponible):
            gemini.classer("c", "m", ["oui"])
    assert len(appels) == 1  # les tours suivants n'attendent pas un service en panne


def test_second_modele_si_le_premier_n_a_plus_de_quota():
    appels = []

    def transport(r):
        appels.append(str(r.url))
        return httpx.Response(429) if "principal" in str(r.url) else sortie_llm('{"etiquette": "oui"}')

    g = Gemini("cle", "principal", "emb", transport=httpx.MockTransport(transport), modele_secours="second")
    assert g.classer("c", "m", ["oui"]) == g.classer("c", "m", ["oui"]) == "oui"
    assert ["principal" in a for a in appels] == [True, False, False]  # le premier est en pause


def test_delai_depasse():
    def lent(_):
        raise httpx.ReadTimeout("trop long")

    gemini, _ = client_gemini(lent)
    with pytest.raises(GeminiIndisponible):
        gemini.vecteurs(["a"])


def test_cle_jamais_dans_l_adresse():
    gemini, appels = client_gemini(lambda _: sortie_llm("{}"))
    gemini.classer("c", "m", ["oui"])
    assert "cle" not in str(appels[0].url) and appels[0].headers["x-goog-api-key"] == "cle"


# ------------------------------------------------------------ contrôle des audios
@pytest.mark.parametrize("entendu,attendu", [
    ("كلمه بصوت عال وهز كتفيه برفق، اتصل بالرقم 141 أو 15.", True),
    ("اقرأ بالعربية الفصحى بصوت هادئ وواضح. كلمه بصوت عال وهز كتفيه برفق، اتصل بالرقم 141 أو 15.", False),
    ("كلمه بصوت عال وهز كتفيه برفق، اتصل بالرقم 414 أو 15.", False),
    ("كلمه بصوت عال وهز كتفيه برفق، اتصل بالرقم 141 أو 145.", False),
    ("كلمه بصوت عال.", False),
])
def test_audio_refuse_s_il_ne_dit_pas_la_fiche(entendu, attendu):
    from app.generer_audio import conforme

    assert conforme("كلّمه بصوت عالٍ وهزّ كتفيه برفق. اتصل بالرقم 141 أو 15.", entendu) is attendu


def test_audio_refuse_jamais_enregistre(monkeypatch):
    import asyncio

    from app import generer_audio as g

    entendu = "Appelez le 414."

    async def synthetiser(modele, langue, texte):
        return b"son"

    async def ecouter(http, mp3, oreille):
        return entendu

    monkeypatch.setattr(g, "synthetiser", synthetiser)
    monkeypatch.setattr(g, "en_mp3", lambda son: son)
    monkeypatch.setattr(g, "ecouter", ecouter)
    assert asyncio.run(g.produire(None, "fr", "Appelez le 141.")) is None
    entendu = "Appelez le 141."
    assert asyncio.run(g.produire(None, "fr", "Appelez le 141.")) == b"son"


def test_audio_darija_orthographe_variable():
    from app.generer_audio import conforme

    texte = "قول ليه يضحك. واش شي جيهة من فمو ولا وجهو طايحة؟"
    assert conforme(texte, "قول له يضحك، واش شي جهة من فمه ولا وجهه طايح؟")
    assert not conforme(texte, "قول له يضحك، واش فمه ولا وجهه طايح؟")


def test_audio_un_mot_oublie():
    from app.generer_audio import conforme

    texte = "Appuyez fort et directement sur la plaie avec un tissu propre, ou avec votre main protégée. Ne relâchez pas."
    assert conforme(texte, texte.lower().replace(",", ""))
    assert not conforme(texte, texte.replace("directement ", ""))


def test_transcription():
    corps = []

    def transport(requete):
        corps.append(json.loads(requete.content))
        if "panne" in str(requete.url):
            return httpx.Response(429)
        return sortie_llm(" ختي كينزف\nليها الدم ")

    g = Gemini("cle", "llm", "emb", transport=httpx.MockTransport(transport),
               modeles_transcription=("panne", "second"))
    assert g.transcrire(b"RIFF", "darija") == "ختي كينزف ليها الدم"
    son, consigne = corps[-1]["contents"][0]["parts"]
    assert son["inlineData"]["mimeType"] == "audio/wav"
    assert "darija" in consigne["text"]


def test_transcription_vide_quand_personne_ne_parle():
    g = Gemini("cle", "llm", "emb", modeles_transcription=("t",),
               transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"candidates": [{"content": {}}]})))
    assert g.transcrire(b"RIFF", "fr") == ""


def test_du_bruit_n_est_pas_une_phrase():
    g = Gemini("cle", "llm", "emb", modeles_transcription=("t",),
               transport=httpx.MockTransport(lambda _: sortie_llm("00:00")))
    assert g.transcrire(b"RIFF", "fr") == ""


def test_un_modele_lent_laisse_du_temps_au_second():
    delais = []

    def transport(requete):
        delais.append(requete.extensions["timeout"]["read"])
        if "principal" in str(requete.url):
            raise httpx.ReadTimeout("trop long")
        return sortie_llm(json.dumps({"etiquette": "oui"}))

    g = Gemini("cle", "principal", "emb", transport=httpx.MockTransport(transport), modele_secours="second", delai_llm=2.5)
    assert g.classer("c", "m", ["oui"]) == "oui"
    assert delais[0] == pytest.approx(1.5, abs=0.05)
