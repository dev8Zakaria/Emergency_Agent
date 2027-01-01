"""Masquage des données personnelles avant tout appel à une API externe (Presidio).

Masqués : téléphones marocains, e-mails, CIN, noms annoncés (« il s'appelle… », « سميتو… »),
prénoms courants (data/lexique/prenoms.yaml) et, en français, les noms trouvés par spaCy.
Les numéros d'urgence ne sont jamais masqués : ce ne sont pas des données personnelles.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

import yaml
from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer, RecognizerRegistry
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_analyzer.predefined_recognizers import EmailRecognizer, SpacyRecognizer
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

from .normalisation import normaliser, ressemble_arabizi, ressemble_francais

logging.getLogger("presidio-analyzer").setLevel(logging.ERROR)

# Chiffres arabes -> latins, caractère pour caractère : les positions ne bougent pas.
_CHIFFRES = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_SEP = r"[\s.\-/]?"
_TELEPHONE = rf"(?<!\d)(?:(?:\+|00){_SEP}212{_SEP}(?:\(0\))?{_SEP}|0)[5-8](?:{_SEP}\d){{8}}(?!\d)"
_LONG_NUMERO = rf"(?<!\d)\d(?:{_SEP}\d){{7,15}}(?!\d)"
_CIN = r"(?<![A-Za-z0-9])[A-Za-z]{1,2}\d{5,6}(?![A-Za-z0-9])"
# Mot(s) qui suivent l'annonce d'un nom. Les verbes latins exigent le mot entier.
_ANNONCES_LATIN = r"(?:m'appelle|s'appelle|s appelle|m appelle|nomm[ée]e?|smi?to|smi?ytou?|smi?tha|smi?ytha|smi?ti|smi?yti)"
_ANNONCES_ARABE = r"(?:سميتو|سميتها|سميتي|سميته|اسمه|اسمها|اسمي|إسمه|إسمها|إسمي|كيتسمى|كتسمى)"
MASQUES = {"PERSON": "<NOM>", "PHONE_NUMBER": "<TEL>", "EMAIL_ADDRESS": "<EMAIL>", "CIN": "<CIN>"}


def _reco(entite: str, motifs: list[tuple[str, float]], drapeaux: int = re.IGNORECASE) -> PatternRecognizer:
    return PatternRecognizer(
        supported_entity=entite, supported_language="fr", global_regex_flags=drapeaux,
        patterns=[Pattern(f"{entite}_{i}", m, s) for i, (m, s) in enumerate(motifs)],
    )


class Masqueur:
    def __init__(self, fichier_prenoms: Path):
        with fichier_prenoms.open(encoding="utf-8") as f:
            prenoms = yaml.safe_load(f)
        latins = "|".join(map(re.escape, prenoms["latin"]))
        arabes = "|".join(map(re.escape, prenoms["arabe"]))
        moteur = NlpEngineProvider(nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "fr", "model_name": "fr_core_news_sm"}],
        }).create_engine()
        registre = RecognizerRegistry(supported_languages=["fr"], recognizers=[
            SpacyRecognizer(supported_language="fr", supported_entities=["PERSON"]),
            EmailRecognizer(supported_language="fr"),
            _reco("PHONE_NUMBER", [(_TELEPHONE, 0.9), (_LONG_NUMERO, 0.6)]),
            _reco("CIN", [(_CIN, 0.6)]),
            # و، ل، ب، ف peuvent être collés devant un prénom arabe.
            _reco("PERSON", [(rf"(?<!\w)(?:{latins})(?!\w)", 0.9), (rf"(?<!\w)[ولبف]?(?:{arabes})(?!\w)", 0.9)]),
        ])
        self._analyse = AnalyzerEngine(nlp_engine=moteur, registry=registre, supported_languages=["fr"])
        self._anonymise = AnonymizerEngine()
        self._operateurs = {e: OperatorConfig("replace", {"new_value": m}) for e, m in MASQUES.items()}

    def masquer(self, texte: str) -> str:
        texte = _masquer_noms_annonces(texte)
        norm = normaliser(texte)
        # Le modèle français prend la darija pour des noms propres : il ne sert que sur du français.
        francais = ressemble_francais(norm) and not ressemble_arabizi(norm)
        resultats = [
            r for r in self._analyse.analyze(texte.translate(_CHIFFRES), language="fr",
                                             entities=list(MASQUES), score_threshold=0.5)
            if francais or (r.recognition_metadata or {}).get("recognizer_name") != "SpacyRecognizer"
        ]
        return self._anonymise.anonymize(text=texte, analyzer_results=resultats, operators=self._operateurs).text


# Nom de famille éventuel : « كريم الفاسي », « Karim Alami ». Les mots médicaux ne sont jamais avalés.
_FAMILLE = r"(?:\s+(?:ال(?!دم|نفس|قلب|عافي|حرق|راس|صدر)\w{3,}|(?-i:[A-Z][a-zé]+)))?"
_ANNONCE = re.compile(
    rf"(?<!\w)({_ANNONCES_LATIN}|{_ANNONCES_ARABE})(\s+)\w+(?:[ -](?:ben|el|al|ait|بن|آيت)[ -]\w+)?{_FAMILLE}",
    re.IGNORECASE,
)


def _masquer_noms_annonces(texte: str) -> str:
    return _ANNONCE.sub(lambda m: f"{m[1]}{m[2]}{MASQUES['PERSON']}", texte)
