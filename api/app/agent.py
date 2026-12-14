"""Graphe de conversation LangGraph.

Un tour = un message ou un appui sur un bouton :

    comprendre ──► demarrer ─┐
               ├─► avancer  ─┤
               ├─► basculer ─┼──► repondre ──► fin du tour
               └─────────────┘   (clarifier, accueil, repeter)

- comprendre : décide l'action à partir du message (mots-clés) ou du bouton.
- demarrer / avancer / basculer : déplacent la position (protocole, étape)
  uniquement le long des transitions déclarées dans les fiches.
- repondre : renvoie le texte de l'étape, lu mot pour mot dans la fiche.

L'état de chaque session est conservé par le checkpointer (en mémoire au sprint 1).
"""

from __future__ import annotations

import operator
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from .interface import Interface
from .nlu.comprehension import Comprehension
from .nlu.normalisation import choisir_langue
from .protocoles import Bibliotheque, Position


class Etat(TypedDict, total=False):
    # Conservé d'un tour à l'autre
    langue: str
    langue_forcee: str | None
    protocole: str | None
    etape: str | None
    historique: Annotated[list[dict], operator.add]
    # Entrée du tour
    message: str | None
    bouton: str | None
    # Calculé à chaque tour
    action: str
    cible: list[str] | None
    comprehension: dict | None
    reponse: dict


DEPLACEMENTS = ("demarrer", "avancer", "basculer")


class Agent:
    def __init__(self, bibliotheque: Bibliotheque, comprehension: Comprehension, interface: Interface):
        self.bib = bibliotheque
        self.comp = comprehension
        self.ui = interface
        self.graphe = self._construire()

    # ------------------------------------------------------------------ graphe
    def _construire(self):
        g = StateGraph(Etat)
        g.add_node("comprendre", self._comprendre)
        for nom in DEPLACEMENTS:
            g.add_node(nom, self._deplacer)
        g.add_node("repondre", self._repondre)

        g.add_edge(START, "comprendre")
        g.add_conditional_edges(
            "comprendre",
            lambda etat: etat["action"] if etat["action"] in DEPLACEMENTS else "repondre",
            {**{nom: nom for nom in DEPLACEMENTS}, "repondre": "repondre"},
        )
        for nom in DEPLACEMENTS:
            g.add_edge(nom, "repondre")
        g.add_edge("repondre", END)
        return g.compile(checkpointer=InMemorySaver())

    def tour(self, session_id: str, message: str | None, bouton: str | None, langue: str | None) -> dict:
        entree: Etat = {"message": message, "bouton": bouton}
        if langue:
            entree["langue_forcee"] = langue
        etat = self.graphe.invoke(entree, {"configurable": {"thread_id": session_id}})
        return {"session_id": session_id, "langue": etat["langue"], **etat["reponse"]}

    # ------------------------------------------------------------------- nœuds
    def _comprendre(self, etat: Etat) -> dict:
        message = (etat.get("message") or "").strip() or None
        bouton = etat.get("bouton")
        langue = etat.get("langue_forcee") or choisir_langue(etat.get("langue"), message)

        position = self._position(etat)
        etape = self.bib.etape(position) if position else None
        en_guidage = etape is not None and etape.type != "fin"

        def decision(action: str, cible: Position | None = None, label: str | None = None,
                     couche: str | None = None, motif: str | None = None) -> dict:
            return {
                "langue": langue,
                "action": action,
                "cible": list(cible) if cible else None,
                "comprehension": {"couche": couche, "label": label, "motif": motif} if label else None,
            }

        if bouton:
            if en_guidage and bouton in etape.reponses:
                cible = self.bib.resoudre(position.protocole, etape.suite[bouton])
                return decision("avancer", cible, bouton, "bouton")
            if not en_guidage and bouton in self.bib.protocoles:
                return decision("demarrer", Position(bouton, self.bib.protocole(bouton).debut), bouton, "bouton")
            return decision("clarifier")

        if not message:
            return decision("accueil" if position is None else "repeter")

        if not en_guidage:
            scenario = self.comp.scenario(message)
            if scenario is None:
                return decision("clarifier")
            cible = Position(scenario.label, self.bib.protocole(scenario.label).debut)
            return decision("demarrer", cible, scenario.label, scenario.couche, scenario.motif)

        protocole = self.bib.protocole(position.protocole)
        reponse = self.comp.reponse(message, etape.reponses)
        suite = self.bib.resoudre(protocole.id, etape.suite[reponse.label]) if reponse else None

        # Aggravation : un scénario plus grave que le protocole en cours est évoqué.
        # Si la réponse mène déjà vers ce protocole (transition prévue par la fiche), on la suit.
        aggravation = self.comp.scenario(message, plus_grave_que=protocole.priorite)
        if aggravation and not (suite and suite.protocole == aggravation.label):
            cible = Position(aggravation.label, self.bib.protocole(aggravation.label).entree)
            return decision("basculer", cible, aggravation.label, aggravation.couche, aggravation.motif)

        if reponse:
            return decision("avancer", suite, reponse.label, reponse.couche, reponse.motif)
        return decision("clarifier")

    def _deplacer(self, etat: Etat) -> dict:
        protocole, etape = etat["cible"]
        return {"protocole": protocole, "etape": etape}

    def _repondre(self, etat: Etat) -> dict:
        langue, action = etat["langue"], etat["action"]
        msg = self.ui.messages
        position = self._position(etat)
        lignes: list[str] = []

        if position is None:
            lignes.append(msg["accueil" if action == "accueil" else "clarifier_scenario"].en(langue))
            return self._sortie(etat, lignes, None, self._boutons_scenarios(langue), termine=False)

        protocole = self.bib.protocole(position.protocole)
        etape = self.bib.etape(position)
        if action == "basculer":
            lignes.append(msg["bascule"].en(langue).format(titre=protocole.titre.en(langue)))

        if etape.type == "fin" and action == "clarifier":
            # Guidage terminé et message non compris : on propose une nouvelle situation.
            lignes.append(msg["clarifier_scenario"].en(langue))
            return self._sortie(etat, lignes, position, self._boutons_scenarios(langue), termine=True)

        if action == "clarifier":
            lignes.append(msg["clarifier_reponse"].en(langue))
        lignes.append(etape.texte.en(langue))
        boutons = [{"valeur": r, "texte": self.ui.boutons[r].en(langue)} for r in etape.reponses]
        return self._sortie(etat, lignes, position, boutons, termine=etape.type == "fin")

    # ----------------------------------------------------------------- outils
    @staticmethod
    def _position(etat: Etat) -> Position | None:
        if etat.get("protocole") and etat.get("etape"):
            return Position(etat["protocole"], etat["etape"])
        return None

    def _boutons_scenarios(self, langue: str) -> list[dict]:
        return [{"valeur": p.id, "texte": p.titre.en(langue)} for p in self.bib.par_priorite()]

    def _sortie(self, etat: Etat, lignes: list[str], position: Position | None,
                boutons: list[dict], termine: bool) -> dict:
        langue = etat["langue"]
        protocole = None
        etape = None
        if position:
            p = self.bib.protocole(position.protocole)
            protocole = {
                "id": p.id,
                "titre": p.titre.en(langue),
                "version": p.version,
                "statut": p.statut,
                "sources": [s.model_dump() for s in p.sources],
            }
            etape = {"id": position.etape, "type": self.bib.etape(position).type}
        comprehension = etat.get("comprehension")
        return {
            "reponse": {
                "numeros_urgence": [
                    {"numero": n.numero, "nom": n.nom.en(langue)} for n in self.ui.numeros_urgence
                ],
                "message": "\n\n".join(lignes),
                "protocole": protocole,
                "etape": etape,
                "boutons": boutons,
                "termine": termine,
                "action": etat["action"],
                "comprehension": comprehension,
            },
            # Journal sans le texte de l'utilisateur (aucune donnée personnelle conservée).
            "historique": [{
                "action": etat["action"],
                "protocole": position.protocole if position else None,
                "etape": position.etape if position else None,
                "label": comprehension["label"] if comprehension else None,
            }],
        }
