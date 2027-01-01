"""BNF-02 : aucune donnée personnelle ne part vers une API externe."""

import pytest

from app.config import DATA_DIR
from app.nlu.masquage import Masqueur


@pytest.fixture(scope="module")
def masquer():
    return Masqueur(DATA_DIR / "lexique" / "prenoms.yaml").masquer


@pytest.mark.parametrize("message,secrets", [
    ("Mon père Hassan Bennani ne respire plus, appelez-moi au 06 61 23 45 67", ["Hassan", "Bennani", "61 23"]),
    ("bba smito Hassan ma kaytnfsch nmra dyali 0661234567", ["Hassan", "0661234567"]),
    ("سميتو كريم الفاسي وما كيتنفسش، نمرتي ٠٦٦١٢٣٤٥٦٧", ["كريم", "الفاسي", "٠٦٦١"]),
    ("أمي فاطمة محروقة +212 6 61-23-45-67", ["فاطمة", "61-23"]),
    ("Monsieur Alaoui fait un malaise", ["Alaoui"]),
    ("3afakom weldi Youssef kaytkhna9", ["Youssef"]),
    ("écrivez à test.patient@example.com, CIN AB123456", ["example.com", "AB123456"]),
    ("il s'appelle Karim Alami et il saigne", ["Karim", "Alami"]),
])
def test_donnees_personnelles_masquees(masquer, message, secrets):
    resultat = masquer(message)
    assert not [s for s in secrets if s in resultat], resultat


@pytest.mark.parametrize("message", [
    "J'ai appelé le 141 et le 15 et le 112",
    "il respire plus",
    "Il saigne beaucoup de la jambe",
    "وليد بنتي طاح ليا فالدروج مابقا كينطق",
    "سميتو ما عرفتهاش الدم كيسيل",
    "il a 60 ans, 30 compressions depuis 10 minutes",
    "SOS mon pti frere a avaler un jouet",
    "rajel tay7 f zn9a w dem kaysil",
])
def test_le_sens_medical_reste(masquer, message):
    mots_utiles = {"141", "15", "112", "respire", "saigne", "jambe", "طاح", "الدم", "60", "avaler", "tay7", "dem"}
    resultat = masquer(message)
    assert [m for m in mots_utiles if m in message and m not in resultat] == [], resultat
