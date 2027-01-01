"""Bilan secouriste : résumé à lire tel quel au régulateur du 141 ou du 15.

Construit uniquement à partir de l'historique du graphe (boutons et réponses), de l'heure,
de la position et de l'âge choisi. Aucun modèle d'IA n'intervient.
"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from .config import FUSEAU
from .interface import Interface
from .protocoles import Bibliotheque, EffetBilan, Position


def construire(bib: Bibliotheque, ui: Interface, session: dict, historique: list[dict], langue: str,
               repere: str | None, maintenant: float) -> dict:
    textes = ui.bilan
    fuseau = ZoneInfo(FUSEAU)

    def heure(t: float) -> str:
        return datetime.fromtimestamp(t, fuseau).strftime("%H:%M")

    def valeur(cle: str, **champs) -> str:
        return textes.valeurs[cle].en(langue).format(**champs)

    etat: dict[str, str] = {}
    observations: dict[str, None] = {}  # ensemble ordonné
    gestes: dict[str, tuple[float, bool]] = {}  # geste -> (heure, terminé)
    parcours: list[str] = []

    def appliquer(effet: EffetBilan | None) -> None:
        if effet is None:
            return
        for champ in ("conscience", "respiration"):
            if v := getattr(effet, champ):
                etat[champ] = v
        if effet.observation:
            observations[effet.observation.en(langue)] = None

    # Une mise à jour des fiches peut retirer des étapes pendant une session : on les ignore.
    historique = [h for h in historique if all(
        bib.existe(Position(*p)) for p in (h.get("de"), (h.get("protocole"), h.get("etape"))) if p and p[0])]
    arrivee = None  # heure d'affichage de l'étape en cours
    for h in historique:
        de = Position(*h["de"]) if h.get("de") else None
        if h["action"] == "demarrer":
            # Nouvelle situation : on repart d'un bilan vierge, les gestes déjà faits restent.
            etat.clear()
            observations.clear()
            parcours.clear()
        if de and (h["action"] == "avancer" or h["label"] == "aggravation"):
            etape = bib.etape(de)
            appliquer(etape.bilan.get(h["label"]))
            if etape.geste:
                nom = etape.geste.en(langue)
                gestes[nom] = (gestes[nom][0] if nom in gestes else arrivee or h["heure"], True)
        if h["action"] == "basculer":
            etat.clear()  # « il réagit » n'est plus sûr si la victime vient de s'aggraver
            appliquer(bib.protocole(h["protocole"]).bilan_escalade)
        if h["action"] in ("demarrer", "avancer", "basculer"):
            arrivee = h["heure"]
            if not parcours or parcours[-1] != h["protocole"]:
                parcours.append(h["protocole"])

    derniere = historique[-1] if historique else None
    if derniere and derniere.get("protocole"):
        # Session reprise après une coupure, sans son début : on part de l'étape affichée.
        arrivee = arrivee or derniere["heure"]
        parcours = parcours or [derniere["protocole"]]
        courante = bib.etape(Position(derniere["protocole"], derniere["etape"]))
        if courante.geste and courante.geste.en(langue) not in gestes:
            gestes[courante.geste.en(langue)] = (arrivee, False)

    inconnu = valeur("inconnu")
    coordonnees = None
    if session["lat"] is not None:
        coordonnees = valeur("gps", lat=f"{session['lat']:.5f}", lon=f"{session['lon']:.5f}")
    fleche = " → " if langue == "fr" else " ← "
    lignes = {
        "debut": valeur("il_y_a", heure=heure(session["debut"]),
                        minutes=max(0, int((maintenant - session["debut"]) // 60))),
        "lieu": " · ".join(x for x in (repere, coordonnees) if x) or None,
        "situation": fleche.join(bib.protocole(p).titre.en(langue) for p in parcours) or None,
        "age": textes.ages[session["age"]].en(langue) if session["age"] else None,
        "conscience": valeur(f"conscience_{etat['conscience']}") if "conscience" in etat else None,
        "respiration": valeur(f"respiration_{etat['respiration']}") if "respiration" in etat else None,
    }
    sortie = [{"champ": c, "libelle": textes.libelles[c].en(langue), "valeurs": [v or inconnu], "connu": bool(v)}
              for c, v in lignes.items()]
    if observations:
        sortie.append({"champ": "observations", "libelle": textes.libelles["observations"].en(langue),
                       "valeurs": list(observations), "connu": True})
    if gestes:
        sortie.append({"champ": "gestes", "libelle": textes.libelles["gestes"].en(langue), "connu": True, "valeurs": [
            valeur("geste_fait" if fini else "geste_en_cours", geste=nom, heure=heure(t))
            for nom, (t, fini) in gestes.items()]})
    return {
        "langue": langue,
        "lignes": sortie,
        "age": session["age"],
        "ages": [{"valeur": k, "texte": v.en(langue)} for k, v in textes.ages.items()],
        "texte": "\n".join(f"{ligne['libelle']} : {' ; '.join(ligne['valeurs'])}" for ligne in sortie),
    }
