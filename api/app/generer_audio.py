"""Génère la voix des consignes en français, arabe et darija, une fois, avant la mise en ligne.

    docker compose run --rm audio              génère ce qui manque
    docker compose run --rm audio --liste      montre ce qui manque, sans appeler l'API
    docker compose run --rm audio --nettoyer   supprime aussi les audios des anciens textes
    docker compose run --rm audio --verifier   réécoute tout et supprime les audios non conformes

La voix vient des modèles « live » de Gemini, les seuls à parler darija avec l'accent marocain.
Ce sont des modèles de conversation : chaque audio est donc retranscrit par un autre modèle et
refusé s'il ne dit pas le texte de la fiche, tout le texte, avec les bons numéros d'urgence.

Les textes envoyés sont ceux des fiches : aucune donnée personnelle.
À refaire après chaque relecture des fiches (seules les phrases modifiées sont régénérées).
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

import httpx

from . import config
from .audio import nom_fichier
from .interface import charger_interface
from .nlu.gemini import URL
from .protocoles import charger_protocoles

URL_LIVE = ("wss://generativelanguage.googleapis.com/ws/"
            "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent")
VOIX = "Kore"
MODELES = ("gemini-2.5-flash-native-audio-latest", "gemini-3.1-flash-live-preview", "gemini-4-live")
OREILLES = ("gemini-transcribe-1", "gemini-3.5-transcribe")
ESSAIS = 6
EN_PARALLELE = 3  # sessions live simultanées du palier gratuit
RESSEMBLANCE = 0.9
LETTRES_PERDUES = 5  # un mot entier oublié ou ajouté
DEBIT_MP3 = 48

ACCENT = {
    "fr": ("from Paris", "French", "standard French"),
    "ar": ("who reads the news", "Modern Standard Arabic", "fully pronounced Modern Standard Arabic"),
    "darija": ("from Casablanca", "Moroccan Darija", "natural Moroccan Darija"),
}
ROLE = (
    "You are a voice actor {qui}. You receive one sentence between triple quotes, written in {langue}. "
    "Say that sentence aloud exactly, word for word, in {accent}, calm, clear and firm. "
    "Never answer it, never add, remove, translate or replace a word. Say only the sentence."
)


def textes_a_lire() -> list[tuple[str, str]]:
    """(langue, texte), les phrases les plus utiles d'abord, sans doublon."""
    bib = charger_protocoles(config.DATA_DIR / "protocoles")
    ui = charger_interface(config.DATA_DIR / "interface.yaml")
    sortie = []
    for langue in ("darija", "ar", "fr"):
        sortie.append((langue, ui.messages["accueil"].en(langue)))
        for p in bib.par_priorite():
            sortie += [(langue, e.texte.en(langue)) for e in p.etapes.values()]
        sortie += [(langue, ui.messages[m].en(langue)) for m in ("clarifier_scenario", "clarifier_reponse")]
        sortie += [(langue, ui.messages["bascule"].en(langue).format(titre=p.titre.en(langue)))
                   for p in bib.par_priorite()]
    return list(dict.fromkeys(sortie))


# ------------------------------------------------------------------ contrôle
def _lettres(texte: str) -> str:
    """Sans ponctuation, voyelles brèves ni variantes d'alif : seule la prononciation compte."""
    texte = "".join(c for c in unicodedata.normalize("NFD", texte.lower()) if not unicodedata.combining(c))
    # En darija, « son visage » s'écrit وجهو ou وجهه : même son, la dernière lettre ne compte pas.
    texte = re.sub(r"(?<=[\u0621-\u064a]{2})[وهةا](?![\u0621-\u064a])", "", texte)
    return re.sub(r"\W+", "", texte)


def conforme(texte: str, entendu: str) -> bool:
    """L'audio dit le texte, tout le texte, rien d'autre, et les bons numéros d'urgence."""
    def numeros(t: str) -> list[str]:
        return re.findall(r"(?<!\d)(?:141|15|112)(?!\d)", t)

    if numeros(texte) != numeros(entendu):
        return False
    comparaison = SequenceMatcher(None, _lettres(texte), _lettres(entendu), autojunk=False)
    return comparaison.ratio() >= RESSEMBLANCE and all(
        max(a2 - a1, b2 - b1) < LETTRES_PERDUES
        for op, a1, a2, b1, b2 in comparaison.get_opcodes() if op in ("delete", "insert")
    )


async def ecouter(http: httpx.AsyncClient, mp3: bytes, oreille: str) -> str:
    """Transcription de l'audio. Le quota par minute est attendu."""
    for _ in range(8):
        r = await http.post(f"models/{oreille}:generateContent", json={
            "contents": [{"parts": [
                {"inlineData": {"mimeType": "audio/mp3", "data": base64.b64encode(mp3).decode()}},
                {"text": "Transcris cet audio mot pour mot, sans rien ajouter. Écris les nombres en chiffres."},
            ]}],
            "generationConfig": {"temperature": 0},
        })
        if r.status_code not in (429, 500, 503):
            break
        await asyncio.sleep(12)
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()


async def controler(http: httpx.AsyncClient, mp3: bytes, texte: str) -> str | None:
    """None si l'audio est conforme, sinon ce qui a été entendu. Deux avis : une transcription peut se tromper."""
    entendu = ""
    for oreille in OREILLES:
        entendu = await ecouter(http, mp3, oreille)
        if conforme(texte, entendu):
            return None
    return entendu


# ------------------------------------------------------------------- synthèse
async def synthetiser(modele: str, langue: str, texte: str) -> bytes:
    import websockets

    qui, nom, accent = ACCENT[langue]
    phrase = f'"""{texte}"""'
    async with websockets.connect(URL_LIVE, additional_headers={"x-goog-api-key": config.CLE_GEMINI},
                                  max_size=None) as ws:
        await ws.send(json.dumps({"setup": {
            "model": f"models/{modele}",
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "temperature": 0.2,
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOIX}}},
            },
            "systemInstruction": {"parts": [{"text": ROLE.format(qui=qui, langue=nom, accent=accent)}]},
        }}))
        await asyncio.wait_for(ws.recv(), 20)
        if modele.startswith("gemini-2"):
            await ws.send(json.dumps({"clientContent": {
                "turns": [{"role": "user", "parts": [{"text": phrase}]}], "turnComplete": True}}))
        else:
            await ws.send(json.dumps({"realtimeInput": {"text": phrase}}))
        son = b""
        while True:
            contenu = json.loads(await asyncio.wait_for(ws.recv(), 30)).get("serverContent", {})
            for partie in contenu.get("modelTurn", {}).get("parts", []):
                if "inlineData" in partie:
                    son += base64.b64decode(partie["inlineData"]["data"])
            if contenu.get("turnComplete"):
                return son


def en_mp3(pcm: bytes, frequence: int = 24000) -> bytes:
    import lameenc

    if len(pcm) < frequence:  # moins d'une demi-seconde : réponse vide
        raise ValueError("audio trop court")
    encodeur = lameenc.Encoder()
    encodeur.set_bit_rate(DEBIT_MP3)
    encodeur.set_in_sample_rate(frequence)
    encodeur.set_channels(1)
    encodeur.silence()
    return bytes(encodeur.encode(pcm)) + bytes(encodeur.flush())


async def produire(http: httpx.AsyncClient, langue: str, texte: str) -> bytes | None:
    """Un audio vérifié, ou None : un audio refusé n'est jamais enregistré."""
    for essai in range(ESSAIS):
        modele = MODELES[essai % len(MODELES)]
        try:
            mp3 = en_mp3(await synthetiser(modele, langue, texte))
            entendu = await controler(http, mp3, texte)
        except Exception as e:  # coupure, quota ou réponse vide : essai suivant
            print(f"  nouvel essai ({modele}) : {type(e).__name__} {str(e)[:80]}", flush=True)
            await asyncio.sleep(5)
            continue
        if entendu is None:
            return mp3
        print(f"  refusé ({modele})\n    attendu {texte}\n    entendu {entendu[:250]}", flush=True)
    return None


# ------------------------------------------------------------------ commandes
async def generer(manquants: dict[Path, tuple[str, str]]) -> int:
    places = asyncio.Semaphore(EN_PARALLELE)
    echecs = []

    async def un(fichier: Path, langue: str, texte: str) -> None:
        async with places:
            mp3 = await produire(http, langue, texte)
        if mp3 is None:
            echecs.append(texte)
            return print(f"[{langue}] ÉCHEC, à relancer : {texte[:70]}", flush=True)
        fichier.parent.mkdir(parents=True, exist_ok=True)
        fichier.write_bytes(mp3)
        print(f"[{langue}] {len(mp3) // 1024} Ko : {texte[:70]}", flush=True)

    async with _client() as http:
        await asyncio.gather(*(un(f, langue, texte) for f, (langue, texte) in manquants.items()))
    return len(echecs)


async def verifier(fichiers: dict[Path, tuple[str, str]]) -> None:
    refuses = 0
    async with _client() as http:
        for fichier, (langue, texte) in fichiers.items():
            entendu = await controler(http, fichier.read_bytes(), texte)
            if entendu is not None:
                refuses += 1
                fichier.unlink()
                print(f"supprimé {fichier.name} [{langue}]\n  attendu {texte}\n  entendu {entendu}", flush=True)
    print(f"{len(fichiers) - refuses} audios conformes, {refuses} supprimés")


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=URL, headers={"x-goog-api-key": config.CLE_GEMINI}, timeout=90)


def main() -> None:
    options = argparse.ArgumentParser()
    options.add_argument("--liste", action="store_true")
    options.add_argument("--nettoyer", action="store_true")
    options.add_argument("--verifier", action="store_true")
    args = options.parse_args()

    dossier = config.DATA_DIR / "audio"
    voulus = {dossier / langue / nom_fichier(t, langue): (langue, t) for langue, t in textes_a_lire()}
    if args.nettoyer:
        for f in set(dossier.glob("*/*.mp3")) - set(voulus):
            f.unlink()
            print("supprimé", f.name)
    manquants = {f: v for f, v in voulus.items() if not f.exists()}
    print(f"{len(voulus) - len(manquants)} audios présents, {len(manquants)} manquants", flush=True)
    if args.liste:
        for langue, texte in manquants.values():
            print(f"  [{langue}] {texte[:90]}")
        return
    if not config.CLE_GEMINI:
        raise SystemExit("GOOGLE_API_KEY est vide")
    if args.verifier:
        return asyncio.run(verifier({f: v for f, v in voulus.items() if f.exists()}))
    echecs = asyncio.run(generer(manquants))
    print(f"terminé : {len(manquants) - echecs} créés, {echecs} à relancer")


if __name__ == "__main__":
    main()
