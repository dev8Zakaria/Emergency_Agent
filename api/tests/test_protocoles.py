import pytest

from app.config import LANGUES
from app.protocoles import Bibliotheque, Protocole

SCENARIOS = {"arret_cardiaque", "etouffement", "hemorragie", "brulure", "inconscience", "avc", "noyade",
             "electrocution", "gaz", "bebe", "allergie", "poitrine", "convulsions", "asthme", "intoxication",
             "chimique", "envenimation", "chaleur", "accident", "diabete", "fracture"}


def test_les_21_scenarios_sont_charges_et_ranges(ag):
    assert set(ag.bib.protocoles) == SCENARIOS
    ranges = [pid for ids in ag.ui.groupes.values() for pid in ids]
    assert sorted(ranges) == sorted(SCENARIOS)


def test_chaque_etape_a_un_texte_dans_chaque_langue(ag):
    for p in ag.bib.protocoles.values():
        for langue in LANGUES:
            assert p.titre.en(langue).strip(), f"{p.id} : titre {langue} vide"
        for eid, etape in p.etapes.items():
            for langue in LANGUES:
                assert etape.texte.en(langue).strip(), f"{p.id}.{eid} : texte {langue} vide"


def test_chaque_fiche_cite_une_source(ag):
    for p in ag.bib.protocoles.values():
        assert p.sources, f"{p.id} : aucune source"


def test_chaque_etape_est_atteignable(ag):
    """Aucune étape morte : chacune est atteinte depuis un début, une entrée d'escalade ou une transition."""
    atteintes = set()
    for p in ag.bib.protocoles.values():
        atteintes |= {(p.id, e) for e in (p.debut, p.entree, p.entree_message, p.entree_sans_respiration) if e}
        for etape in p.etapes.values():
            atteintes |= {tuple(ag.bib.resoudre(p.id, c)) for c in etape.suite.values()}
    toutes = {(p.id, e) for p in ag.bib.protocoles.values() for e in p.etapes}
    assert toutes - atteintes == set()


def test_chaque_protocole_peut_se_terminer(ag):
    """Depuis le début de chaque fiche, une étape « fin » est atteignable."""
    for p in ag.bib.protocoles.values():
        vues, a_voir = set(), [(p.id, p.debut)]
        while a_voir:
            pos = a_voir.pop()
            if pos in vues:
                continue
            vues.add(pos)
            etape = ag.bib.protocoles[pos[0]].etapes[pos[1]]
            a_voir += [tuple(ag.bib.resoudre(pos[0], c)) for c in etape.suite.values()]
        assert any(ag.bib.protocoles[pid].etapes[e].type == "fin" for pid, e in vues), p.id


def _fiche(**modifs):
    base = {
        "id": "test", "version": "0.1", "statut": "brouillon", "priorite": 1,
        "titre": {"fr": "t", "ar": "t", "darija": "t"}, "description": "d", "sources": [{"nom": "s"}],
        "debut": "a",
        "etapes": {"a": {"type": "consigne", "texte": {"fr": "x", "ar": "x", "darija": "x"},
                         "suite": {"fait": "b"}},
                   "b": {"type": "fin", "texte": {"fr": "y", "ar": "y", "darija": "y"}}},
    }
    base.update(modifs)
    return Protocole.model_validate(base)


def test_une_transition_vers_une_etape_inexistante_est_refusee():
    fiche = _fiche()
    fiche.etapes["a"].suite["fait"] = "inexistante"
    with pytest.raises(ValueError, match="inexistante"):
        Bibliotheque({"test": fiche})


def test_une_question_sans_reponse_non_est_refusee():
    with pytest.raises(ValueError):
        _fiche(etapes={"a": {"type": "question", "texte": {"fr": "?", "ar": "?", "darija": "?"},
                             "suite": {"oui": "a"}}})
