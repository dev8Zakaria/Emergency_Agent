import pytest

from app.config import DATA_DIR
from app.evaluation import charger_jeu, evaluer
from app.nlu.normalisation import choisir_langue, normaliser

# Seuils de non-régression, fixés juste sous les scores mesurés au sprint 1.
# Le jeu de test a été écrit en même temps que le lexique : ces scores sont
# optimistes. Ajoutez des phrases écrites par d'autres personnes pour une mesure honnête.
SEUIL_SCENARIO = 0.90
SEUIL_REPONSE = 0.90


@pytest.mark.parametrize("brut,attendu", [
    ("Il s'est BRÛLÉ !!!", "il s est brule"),
    ("ouiiii", "oui"),
    ("مَا كَيْتْنَفَّسْشْ", "ما كيتنفسش"),
    ("إنه مغمى عليه", "انه مغمي عليه"),
    ("son cœur", "son coeur"),
])
def test_normalisation(brut, attendu):
    assert normaliser(brut) == attendu


@pytest.mark.parametrize("precedente,message,attendue", [
    (None, "il ne respire pas", "fr"),
    (None, "ما كيتنفسش", "darija"),
    (None, "3afak bba ma b9ach kaytnfs", "darija"),
    ("darija", "ok", "darija"),
    ("fr", "ih", "fr"),
    ("ar", "لا يتنفس", "ar"),
])
def test_choix_de_la_langue(precedente, message, attendue):
    assert choisir_langue(precedente, message) == attendue


def test_negation_plus_longue_l_emporte(ag):
    assert ag.comp.reponse("non il respire pas", ("oui", "non", "ne_sait_pas")).label == "non"
    assert ag.comp.reponse("il respire", ("oui", "non", "ne_sait_pas")).label == "oui"
    assert ag.comp.reponse("لا ما كيتنفسش", ("oui", "non", "ne_sait_pas")).label == "non"


def test_oui_vaut_fait_a_une_consigne(ag):
    assert ag.comp.reponse("oui", ("fait",)).label == "fait"


def test_scenario_le_plus_grave_l_emporte(ag):
    # « ne répond pas » (inconscience) + « ne respire pas » (arrêt) -> arrêt cardiaque
    assert ag.comp.scenario("il ne repond pas et il ne respire pas").label == "arret_cardiaque"


def test_aggravation_ignore_les_scenarios_moins_graves(ag):
    assert ag.comp.scenario("il s'est brûlé", aggravation_de=ag.bib.protocole("hemorragie")) is None
    # Seule une urgence vitale interrompt une fiche : une brûlure n'interrompt pas l'asthme.
    assert ag.comp.scenario("il s'est brûlé", aggravation_de=ag.bib.protocole("asthme")) is None
    assert ag.comp.scenario("il ne respire plus", aggravation_de=ag.bib.protocole("asthme")).label == "arret_cardiaque"


def test_jeu_de_test_au_dessus_des_seuils(ag):
    resultat = evaluer(ag.comp, charger_jeu(DATA_DIR / "eval" / "eval_set.jsonl"))
    exactitude = resultat["exactitude"]
    erreurs = "\n".join(f"{e['texte']} -> {e['predit']} (attendu {e['attendu']})" for e in resultat["erreurs"])
    assert exactitude["scenario"]["total"] >= SEUIL_SCENARIO, erreurs
    assert exactitude["reponse"]["total"] >= SEUIL_REPONSE, erreurs
