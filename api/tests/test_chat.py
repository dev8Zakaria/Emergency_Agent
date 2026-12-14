"""Scénarios de bout en bout via l'API /chat."""


def envoyer(client, session=None, **champs):
    r = client.post("/chat", json={"session_id": session, **champs})
    assert r.status_code == 200, r.text
    return r.json()


def test_health(client):
    assert client.get("/health").json() == {"statut": "ok", "protocoles": 6}


def test_accueil_affiche_les_numeros_et_les_scenarios(client):
    r = envoyer(client)
    assert [n["numero"] for n in r["numeros_urgence"]] == ["141", "15", "112"]
    assert "141" in r["message"]
    assert r["boutons"][0]["valeur"] == "arret_cardiaque"  # le plus grave en premier
    assert len(r["boutons"]) == 6
    assert r["session_id"]


def test_arret_cardiaque_de_bout_en_bout_en_francais(client, ag):
    r = envoyer(client, message="vite il ne respire pas")
    s = r["session_id"]
    assert r["langue"] == "fr"
    assert (r["protocole"]["id"], r["etape"]["id"]) == ("arret_cardiaque", "verifier_conscience")
    # Le texte renvoyé est exactement celui de la fiche.
    fiche = ag.bib.protocole("arret_cardiaque")
    assert r["message"] == fiche.etapes["verifier_conscience"].texte.fr

    r = envoyer(client, s, bouton="non")
    assert r["etape"]["id"] == "liberer_voies"
    assert [b["valeur"] for b in r["boutons"]] == ["fait"]

    r = envoyer(client, s, message="c'est fait")
    assert r["etape"]["id"] == "verifier_respiration"

    r = envoyer(client, s, message="non il respire pas")
    assert r["etape"]["id"] == "appel_secours"

    r = envoyer(client, s, message="ok")
    assert r["etape"]["id"] == "compressions"

    r = envoyer(client, s, bouton="fait")
    assert r["etape"]["id"] == "continuer"
    assert r["termine"] is True
    assert r["numeros_urgence"]  # toujours visibles, même à la fin


def test_etouffement_en_darija(client, ag):
    r = envoyer(client, message="عتقوني ولدي تخنق")
    assert r["langue"] == "darija"
    assert r["protocole"]["id"] == "etouffement"
    assert r["message"] == ag.bib.protocole("etouffement").etapes["peut_tousser"].texte.darija
    assert r["boutons"][0]["texte"] == "إيه"

    r = envoyer(client, r["session_id"], message="لا")
    assert r["etape"]["id"] == "claques_dos"


def test_arabizi_repond_en_darija(client):
    r = envoyer(client, message="3afak weldi kaynzf bzaf")
    assert r["langue"] == "darija"
    assert r["protocole"]["id"] == "hemorragie"


def test_arabe_standard_si_la_langue_est_choisie(client, ag):
    r = envoyer(client, message="طفلي يختنق", langue="ar")
    assert r["langue"] == "ar"
    assert r["message"] == ag.bib.protocole("etouffement").etapes["peut_tousser"].texte.ar


def test_bascule_vers_un_scenario_plus_grave(client):
    r = envoyer(client, message="il saigne beaucoup de la jambe")
    assert r["protocole"]["id"] == "hemorragie"
    r = envoyer(client, r["session_id"], message="attendez il ne respire plus")
    assert r["action"] == "basculer"
    assert (r["protocole"]["id"], r["etape"]["id"]) == ("arret_cardiaque", "appel_secours")
    assert r["message"].startswith("La situation a changé : Arrêt cardiaque.")


def test_transition_prevue_par_la_fiche_n_est_pas_une_bascule(client):
    r = envoyer(client, bouton="inconscience")
    s = r["session_id"]
    envoyer(client, s, bouton="non")             # ne réagit pas
    envoyer(client, s, bouton="fait")            # voies aériennes libérées
    r = envoyer(client, s, message="non il ne respire pas")
    assert r["action"] == "avancer"
    assert (r["protocole"]["id"], r["etape"]["id"]) == ("arret_cardiaque", "appel_secours")


def test_message_incompris_au_debut(client):
    r = envoyer(client, message="bonjour")
    assert r["action"] == "clarifier"
    assert r["protocole"] is None
    assert len(r["boutons"]) == 6


def test_message_incompris_pendant_une_question(client, ag):
    r = envoyer(client, bouton="avc")
    r = envoyer(client, r["session_id"], message="banane")
    assert r["action"] == "clarifier"
    assert r["etape"]["id"] == "visage"  # on reste sur la même étape
    assert r["message"].endswith(ag.bib.protocole("avc").etapes["visage"].texte.fr)
    assert [b["valeur"] for b in r["boutons"]] == ["oui", "non", "ne_sait_pas"]


def test_bouton_invalide(client):
    r = envoyer(client, bouton="arret_cardiaque")
    r = envoyer(client, r["session_id"], bouton="nimporte_quoi")
    assert r["action"] == "clarifier"
    assert r["etape"]["id"] == "verifier_conscience"


def test_nouvelle_situation_apres_la_fin(client):
    r = envoyer(client, bouton="avc")
    s = r["session_id"]
    for _ in range(3):
        r = envoyer(client, s, bouton="non")
    assert r["etape"]["id"] == "doute" and r["termine"]
    r = envoyer(client, s, message="maintenant il s'est évanoui")
    assert r["action"] == "demarrer"
    assert r["protocole"]["id"] == "inconscience"


def test_message_trop_long_refuse(client):
    r = client.post("/chat", json={"message": "a" * 501})
    assert r.status_code == 422
