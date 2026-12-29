import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shadowx_word_atoms import ATOMS, RECIPES, sentence_text, validate
from shadowx_voice_bank import BY_ID

def test_recettes_valides_et_nouvelles():
    bank = {s["text"] for s in BY_ID.values()}
    for r in RECIPES:
        assert validate(r) == [], r["name"]
        for ids in r["sentences"]:
            assert sentence_text(ids) not in bank

def test_atomes_bornes_coherentes():
    for aid, (seg_id, a, b, text) in ATOMS.items():
        seg = BY_ID[seg_id]
        assert 0 <= a < b <= seg["end_s"] - seg["start_s"] + 0.01, aid
        assert text.strip(), aid

def test_phrase_multi_voix_refusee():
    bad = {"name": "x", "titre": "x",
           "sentences": [["v-ahsan", "z-kbir"]]}
    assert validate(bad)
