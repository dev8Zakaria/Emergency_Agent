"""Normalisation du texte avant comparaison avec le lexique.

Le même traitement est appliqué aux messages et aux mots-clés, pour que
« Brûlé !!! », « brule » et « brulé » se comparent de la même façon.
"""

from __future__ import annotations

import re
import unicodedata

_ARABE = re.compile(r"[؀-ۿ]")
_LATIN = re.compile(r"[a-z]")
# Lettres arabes à unifier (après suppression des harakat et des hamzas combinantes).
_TABLE_ARABE = str.maketrans({"ى": "ي", "ة": "ه", "ڭ": "ك", "گ": "ك", "ڤ": "ف", "پ": "ب", "چ": "ج", "ـ": ""})
_LIGATURES = str.maketrans({"œ": "oe", "æ": "ae"})
_REPETITIONS = re.compile(r"(.)\1+")
_PONCTUATION = re.compile(r"[^\w\s]|_")
_ESPACES = re.compile(r"\s+")

# Indices d'arabizi : chiffres utilisés comme lettres (3 = ع, 7 = ح, 9 = ق, 5 = خ, 2 = ء).
_CHIFFRE_LETTRE = re.compile(r"[a-z][23579]|[23579][a-z]")
_MOTS_DARIJA = {
    "wach", "chno", "chnou", "dyal", "dial", "dyalo", "rah", "raha", "safi", "wakha",
    "daba", "walo", "bzaf", "kayn", "kayna", "machi", "lih", "liha", "3afak", "bba",
}
_MOTS_FRANCAIS = {
    "il", "elle", "est", "ne", "pas", "le", "les", "des", "du", "de", "un", "une",
    "je", "j", "c", "ca", "et", "y", "sur", "dans", "mon", "son", "sa", "qui", "que",
    "mais", "plus", "tres", "au", "aux", "en", "on", "a",
}


def normaliser(texte: str) -> str:
    texte = texte.lower().translate(_LIGATURES)
    # NFKD sépare accents, harakat et hamzas de leur lettre ; on les retire.
    texte = "".join(c for c in unicodedata.normalize("NFKD", texte) if not unicodedata.combining(c))
    texte = texte.translate(_TABLE_ARABE)
    texte = _PONCTUATION.sub(" ", texte)
    texte = _REPETITIONS.sub(r"\1", texte)  # « ouiii » -> « oui »
    return _ESPACES.sub(" ", texte).strip()


def contient_arabe(texte: str) -> bool:
    return bool(_ARABE.search(texte))


def contient_latin(texte: str) -> bool:
    return bool(_LATIN.search(texte))


def ressemble_arabizi(texte_normalise: str) -> bool:
    mots = set(texte_normalise.split())
    return bool(_CHIFFRE_LETTRE.search(texte_normalise)) or bool(mots & _MOTS_DARIJA)


def ressemble_francais(texte_normalise: str) -> bool:
    return bool(set(texte_normalise.split()) & _MOTS_FRANCAIS)


def choisir_langue(precedente: str | None, message: str | None) -> str:
    """Langue de réponse : on suit le message s'il donne un signal net, sinon on garde la précédente.

    L'arabe standard n'est pas distingué de la darija : l'utilisateur peut
    choisir « ar » explicitement (paramètre langue de l'API).
    Une réponse courte comme « ok » ou « ih » ne fait pas changer de langue.
    """
    norm = normaliser(message or "")
    if not norm:
        return precedente or "fr"
    if contient_arabe(norm):
        return precedente if precedente in ("ar", "darija") else "darija"
    if ressemble_arabizi(norm) and not ressemble_francais(norm):
        return "darija"
    if ressemble_francais(norm):
        return "fr"
    return precedente or "fr"
