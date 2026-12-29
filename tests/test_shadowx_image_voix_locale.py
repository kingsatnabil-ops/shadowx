import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shadowx_documentaire_autonome as doc
import shadowx_image_voix_locale as ivl
from PIL import Image


def test_doctor_honnete_sans_promesse():
    d = ivl.doctor()
    assert d["paid"] is False and d["needs_network"] is False
    # Installation partielle possible (ex. VPS : binaire Piper présent,
    # voix absente) : available=False, composant manquant visible.
    for bloc, modele in (("image_locale", "model"),
                         ("voix_locale", "voice")):
        assert isinstance(d[bloc]["available"], bool)
        assert d[bloc]["available"] is bool(
            d[bloc]["binary"] and d[bloc][modele])


def test_refus_explicite_si_outil_absent(tmp_path, monkeypatch):
    monkeypatch.setattr(ivl, "find_voice_engine", lambda: (None, None))
    monkeypatch.setattr(ivl, "find_image_engine", lambda: (None, None))
    for fn in (lambda: ivl.synth_voice("Bonjour.", tmp_path / "v.wav"),
               lambda: ivl.generate_image("pyramid", tmp_path / "i.png")):
        try:
            fn()
            raise AssertionError("absence acceptée en silence")
        except RuntimeError as e:
            assert "absente" in str(e)


def test_prompts_image_tous_chapitres():
    for subject, spec in doc.SUBJECTS.items():
        for ch in spec["chapters"]:
            prompt = doc.IMAGE_PROMPTS[(subject, ch["key"])]
            assert "photorealistic" in prompt
            assert "logo" not in prompt.lower()


def test_render_image_frame_formats():
    spec = doc.chapter_spec(doc.CHAPTERS_EGYPTE[0], 3, 0)
    base = Image.new("RGB", (640, 360), (200, 160, 110))
    assert doc.render_image_frame(spec, base, 1, 15).size == (1280, 720)
    assert doc.render_image_frame(
        spec, base, 1, 15, "vertical").size == (720, 1280)


def test_doctor_documentaire_expose_image_voix():
    d = doc.doctor()
    assert "image_voix_locale" in d
    assert d["photorealistic"] is False  # jamais prétendu


def test_preset_pro_sd15_et_lcm():
    # Retour Nabil 28 déc. 2026 : image faible (masses oranges).
    p = ivl.model_preset("stable-diffusion-v1-5-pruned-emaonly-Q4_0.gguf")
    assert p == dict(sampler="dpm++2m", scheduler="karras",
                     steps=28, cfg_scale=7.5)
    lcm = ivl.model_preset("DreamShaper8_LCM_q8_0.gguf")
    assert lcm["sampler"] == "lcm" and lcm["steps"] == 8
    assert lcm["cfg_scale"] == 2.0


def test_prompt_renforce_qualite():
    p = ivl.enhance_prompt("ancient Egyptian workers, pyramid")
    assert "highly detailed" in p and "sharp focus" in p
    # idempotent
    assert ivl.enhance_prompt(p) == p
    assert "worst quality" in ivl.NEGATIVE_DEFAULT
    assert "orange blobs" in ivl.NEGATIVE_DEFAULT
