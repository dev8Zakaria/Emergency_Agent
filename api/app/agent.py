"""Graphe de conversation LangGraph.

Un tour = un message ou un appui sur un bouton :

    comprendre ──► demarrer ─┐
               ├─► avancer  ─┤
               ├─► basculer ─┼──► repondre ──► fin du tour
               └─────────────┘   (clarifier, accueil, repeter)

- comprendre : décide l'action à partir du message (3 couches, voir nlu/) ou du bouton.
- demarrer / avancer / basculer : déplacent la position (protocole, étape)
  uniquement le long des transitions déclarées dans les fiches.
- repondre : renvoie le texte de l'étape, lu mot pour mot dans la fiche.

L'état de chaque session est conservé en SQLite par le checkpointer. Le message de
l'utilisateur n'entre jamais dans l'état : il passe par le contexte du tour, qui n'est
pas enregistré.
"""

from __future__ import annotations

import operator
import time
from dataclasses import dataclass
from typing import Annotated, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from .audio import Audio
from .interface import Interface
from .nlu.comprehension import Comprehension, Resultat
from .nlu.normalisation import choisir_langue
from .protocoles import Bibliotheque, Position, Textes


@dataclass(frozen=True)
class Tour:
    """Entrée d'un tour, jamais enregistrée (contexte LangGraph)."""

    message: str | None = None
    bouton: str | None = None
    # Reprise après une coupure réseau : étape d'où partir (None = état de la session).
    depuis: Position | None = None


class Etat(TypedDict, total=False):
    # Conservé d'un tour à l'autre
    langue: str
    langue_forcee: str | None
    protocole: str | None
    etape: str | None
    historique: Annotated[list[dict], operator.add]
    # Heure du tour
    heure: float
    # Calculé à chaque tour
    action: str
    de: list[str] | None
    cible: list[str] | None
    comprehension: dict | None
    reponse: dict


DEPLACEMENTS = ("demarrer", "avancer", "basculer")


class Agent:
    def __init__(self, bibliotheque: Bibliotheque, comprehension: Comprehension, interface: Interface,
                 audio: Audio | None = None, checkpointer: BaseCheckpointSaver | None = None):
        self.bib = bibliotheque
        self.comp = comprehension
        self.ui = interface
        self.audio = audio
        self._checkpointer = checkpointer or InMemorySaver()
        self.graphe = self._construire()

    # ------------------------------------------------------------------ graphe
    def _construire(self):
        g = StateGraph(Etat, context_schema=Tour)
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
        return g.compile(checkpointer=self._checkpointer)

    def tour(self, session_id: str, message: str | None, bouton: str | None, langue: str | None,
             depuis: Position | None = None) -> dict:
        entree: Etat = {"heure": time.time()}
        if langue:
            entree["langue_forcee"] = langue
        etat = self.graphe.invoke(
            entree,
            {"configurable": {"thread_id": session_id}},
            context=Tour((message or "").strip() or None, bouton, depuis),
            durability="exit",  # un seul enregistrement par tour
        )
        return {"session_id": session_id, "langue": etat["langue"], **etat["reponse"]}

    def historique(self, session_id: str) -> tuple[list[dict], str]:
        valeurs = self.graphe.get_state({"configurable": {"thread_id": session_id}}).values
        return valeurs.get("historique", []), valeurs.get("langue", "fr")

    # ------------------------------------------------------------------- nœuds
    def _comprendre(self, etat: Etat, runtime: Runtime[Tour]) -> dict:
        message, bouton, depuis = runtime.context.message, runtime.context.bouton, runtime.context.depuis
        langue = etat.get("langue_forcee") or choisir_langue(etat.get("langue"), message)
        if depuis:
            etat = {**etat, "protocole": depuis.protocole, "etape": depuis.etape}

        position = self._position(etat)
        etape = self.bib.etape(position) if position else None
        en_guidage = etape is not None and etape.type != "fin"

        def decision(action: str, cible: Position | None = None, label: str | None = None,
                     couche: str | None = None, motif: str | None = None, deja: list[str] | None = None) -> dict:
            return {
                "langue": langue,
                "action": action,
                "protocole": etat.get("protocole"),
                "etape": etat.get("etape"),
                "de": list(position) if position else None,
                "cible": list(cible) if cible else None,
                "comprehension": {"couche": couche, "label": label, "motif": motif, "deja": deja or []}
                if label else None,
            }

        def entrer(action: str, trouve: Resultat) -> dict:
            """Commence la fiche, ou y bascule, sans redemander ce qui est déjà dit ou fait."""
            cible, deja = self._entree(trouve.label, action == "basculer", message, etat.get("historique", []))
            return decision(action, cible, trouve.label, trouve.couche, trouve.motif, deja)

        def aggraver(couche: str, motif: str | None = None) -> dict:
            """L'aggravation prévue par l'étape : la fiche dit elle-même où aller."""
            cible = self.bib.resoudre(position.protocole, etape.suite["aggravation"])
            return decision("basculer", cible, "aggravation", couche, motif)

        prevue = etape is not None and "aggravation" in etape.suite

        if bouton:
            if bouton == "aggravation" and prevue:
                return aggraver("bouton")
            if en_guidage and bouton in etape.reponses:
                cible = self.bib.resoudre(position.protocole, etape.suite[bouton])
                return decision("avancer", cible, bouton, "bouton")
            if bouton in self.bib.protocoles:  # y compris en cours de guidage : « Autre situation »
                return decision("demarrer", Position(bouton, self.bib.protocole(bouton).debut), bouton, "bouton")
            return decision("clarifier")

        if not message:
            return decision("accueil" if position is None else "repeter")

        if not en_guidage:
            scenario = self.comp.analyser_scenario(message)
            if scenario is None:
                return decision("clarifier")
            if prevue and scenario.label == "inconscience" != position.protocole:
                return aggraver(scenario.couche, scenario.motif)
            # Guidage terminé mais la victime s'aggrave : même entrée directe qu'en cours de guidage.
            plus_grave = position and (self.bib.protocole(scenario.label).priorite
                                       < self.bib.protocole(position.protocole).priorite)
            return entrer("basculer" if plus_grave else "demarrer", scenario)

        protocole = self.bib.protocole(position.protocole)
        reponse, aggravation = self.comp.analyser_tour(message, protocole, etape)
        suite = self.bib.resoudre(protocole.id, etape.suite[reponse.label]) if reponse else None

        # Aggravation : un scénario plus grave que le protocole en cours est évoqué.
        # Si la réponse mène déjà vers ce protocole (transition prévue par la fiche), on la suit.
        if aggravation and prevue and aggravation.label == "inconscience":
            return aggraver(aggravation.couche, aggravation.motif)
        if aggravation and not (suite and suite.protocole == aggravation.label):
            return entrer("basculer", aggravation)

        if reponse:
            return decision("avancer", suite, reponse.label, reponse.couche, reponse.motif)
        return decision("clarifier")

    def _entree(self, protocole_id: str, escalade: bool, message: str,
                historique: list[dict]) -> tuple[Position, list[str]]:
        """Première étape utile de la fiche, et ce qui a permis d'en sauter.

        Réservé aux messages : les boutons suivent la fiche telle quelle, comme sans réseau.
        """
        p = self.bib.protocole(protocole_id)
        deja = []
        if p.entree_sans_respiration and self.comp.sans_respiration(message):
            etape_id = p.entree_sans_respiration
            deja.append("respiration")
        else:
            etape_id = p.entree if escalade else p.entree_message or p.debut
        position = Position(p.id, etape_id)
        faites = [Position(*h["de"]) for h in historique if h["action"] == "avancer"]
        appele = any(self.bib.existe(f) and self.bib.etape(f).appel for f in faites)
        while appele and self.bib.etape(position).appel:
            position = self.bib.resoudre(position.protocole, self.bib.etape(position).suite["fait"])
            if "appel" not in deja:
                deja.append("appel")
        return position, deja

    def _deplacer(self, etat: Etat) -> dict:
        protocole, etape = etat["cible"]
        return {"protocole": protocole, "etape": etape}

    def _repondre(self, etat: Etat) -> dict:
        langue, action = etat["langue"], etat["action"]
        msg = self.ui.messages
        position = self._position(etat)
        lignes: list[dict] = []

        def dire(textes: Textes, titre: Textes | None = None) -> None:
            lignes.append(self._ligne(textes, langue, titre))

        if position is None:
            dire(msg["accueil" if action in ("accueil", "repeter") else "clarifier_scenario"])
            return self._sortie(etat, lignes, None, self._boutons_scenarios(langue), termine=False)

        protocole = self.bib.protocole(position.protocole)
        etape = self.bib.etape(position)
        if action == "basculer":
            dire(msg["bascule"], protocole.titre)

        if etape.type == "fin" and action == "clarifier":
            # Guidage terminé et message non compris : on propose une nouvelle situation.
            dire(msg["clarifier_scenario"])
            return self._sortie(etat, lignes, position, self._boutons_scenarios(langue), termine=True)

        if action == "clarifier":
            dire(msg["clarifier_reponse"])
        dire(etape.texte)
        boutons = [{"valeur": r, "texte": (etape.boutons.get(r) or self.ui.boutons[r]).en(langue)}
                   for r in etape.reponses]
        return self._sortie(etat, lignes, position, boutons, termine=etape.type == "fin")

    # ----------------------------------------------------------------- outils
    def _position(self, etat: Etat) -> Position | None:
        """Étape en cours ; None à l'accueil, ou si la fiche a changé et que l'étape n'existe plus."""
        if etat.get("protocole") and etat.get("etape"):
            position = Position(etat["protocole"], etat["etape"])
            return position if self.bib.existe(position) else None
        return None

    def _boutons_scenarios(self, langue: str) -> list[dict]:
        return [{"valeur": pid, "texte": self.bib.protocole(pid).titre.en(langue), "groupe": groupe}
                for groupe, ids in self.ui.groupes.items() for pid in ids]

    def _ligne(self, textes: Textes, langue: str, titre: Textes | None = None) -> dict:
        """Une phrase à afficher, et son audio s'il existe (sinon l'appareil la lit)."""
        texte = textes.en(langue).format(titre=titre.en(langue)) if titre else textes.en(langue)
        return {"texte": texte, "langue": langue, "audio": self.audio.url(texte, langue) if self.audio else None}

    def _sortie(self, etat: Etat, lignes: list[dict], position: Position | None,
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
            e = self.bib.etape(position)
            etape = {"id": position.etape, "type": e.type, "pictogramme": e.pictogramme, "metronome": e.metronome,
                     "telephone": e.telephone}
        comprehension = etat.get("comprehension")
        return {
            "reponse": {
                "numeros_urgence": [
                    {"numero": n.numero, "nom": n.nom.en(langue)} for n in self.ui.numeros_urgence
                ],
                "message": "\n\n".join(ligne["texte"] for ligne in lignes),
                "lignes": lignes,
                "protocole": protocole,
                "etape": etape,
                "boutons": boutons,
                "termine": termine,
                "action": etat["action"],
                "comprehension": comprehension,
            },
            # Journal sans le texte de l'utilisateur (aucune donnée personnelle conservée).
            "historique": [{
                "heure": etat["heure"],
                "de": etat.get("de"),
                "couche": comprehension["couche"] if comprehension else None,
                "action": etat["action"],
                "protocole": position.protocole if position else None,
                "etape": position.etape if position else None,
                "label": comprehension["label"] if comprehension else None,
            }],
        }
