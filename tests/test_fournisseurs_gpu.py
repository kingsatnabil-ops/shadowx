#!/usr/bin/env python3
"""Tests fournisseurs GPU : routage 0 € d'abord, refus dépense par
défaut, RAEA/Higgsfield/RunPod honnêtes. Aucun réseau, aucun compte."""
import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import shadowx_fournisseurs_gpu as fg  # noqa: E402


def _route(plan, fid):
    return next(r for r in plan["routes"] if r["id"] == fid)


def test_catalogue_ordre_et_routes():
    cat = fg.catalogue()
    assert [f["id"] for f in cat] == [
        "local-cpu", "kaggle", "gemini-flow", "raea",
        "higgsfield", "runpod"]
    assert [f["priorite"] for f in cat] == [1, 2, 3, 4, 5, 6]
    # Copies défensives : muter le retour ne touche pas le catalogue.
    cat[0]["paid"] = True
    assert fg.catalogue()[0]["paid"] is False


def test_raea_catalogue_seulement_fsl_gpu():
    raea = next(f for f in fg.catalogue() if f["id"] == "raea")
    assert "FSL-1.1-ALv2" in raea["licence"]
    assert "pas OSI" in raea["licence"]
    assert raea["statut"].startswith("catalogue-seulement")
    assert "Vulkan" in raea["prerequis"]
    assert raea["repo"] == "github.com/shinyobjectz/raea"
    assert raea["generation_vraie"] is False


def test_runpod_tarifs_et_payant():
    assert fg.RUNPOD_TARIFS_USD_H == {"secure": 0.27, "community": 0.16}
    rp = next(f for f in fg.catalogue() if f["id"] == "runpod")
    assert rp["paid"] is True and rp["statut"] == "refuse-par-defaut"
    assert fg.cout_estime_usd("runpod", 2, "community") == 0.32
    assert fg.cout_estime_usd("runpod", 1, "secure") == 0.27
    assert fg.cout_estime_usd("local-cpu") == 0.0
    assert fg.cout_estime_usd("higgsfield") is None  # jamais inventé


def test_plan_defaut_local_paid_false():
    p = fg.plan("clip cartoon 2D")
    assert p["recommande"] == "local-cpu"
    assert p["paid"] is False and p["publie"] is False
    assert p["cout_estime_usd"] == 0.0 and p["refus"] is None


def test_photorealiste_kaggle_avant_gemini():
    p = fg.plan("visage photoréaliste")
    assert p["l3_requis"] is True
    assert _route(p, "local-cpu")["etat"] == "bloque"
    assert p["recommande"] == "kaggle"  # ordre : Kaggle > Gemini
    assert p["paid"] is False
    p2 = fg.plan("nouveau personnage", nouveau_visage=True,
                 kaggle_dispo=False)
    assert p2["recommande"] == "gemini-flow"
    assert p2["paid"] is False


def test_sans_route_gratuite_refus_sans_depense():
    p = fg.plan("visage photoréaliste", kaggle_dispo=False,
                gemini_dispo=False)
    assert p["recommande"] is None and p["paid"] is False
    assert p["refus"] and "oui dépense" in p["refus"]
    assert _route(p, "runpod")["etat"] == "bloque"
    assert _route(p, "higgsfield")["etat"] == "bloque"
    assert _route(p, "raea")["etat"] == "bloque"  # pas de GPU


def test_raea_conditionnel_seulement_si_gpu():
    p = fg.plan("rendu 3D", gpu_local=True)
    r = _route(p, "raea")
    assert r["etat"] == "conditionnel"
    assert "FSL" in r["raison"] and "audit" in r["raison"]
    # Le local CPU reste recommandé avant RAEA pour un besoin non L3.
    assert p["recommande"] == "local-cpu"


def test_higgsfield_seulement_si_30d_zero_confirme():
    base = dict(kaggle_dispo=False, gemini_dispo=False)
    p = fg.plan("visage photoréaliste", **base)
    assert _route(p, "higgsfield")["etat"] == "bloque"
    p2 = fg.plan("visage photoréaliste",
                 higgsfield_30d_zero_confirme=True, **base)
    assert _route(p2, "higgsfield")["etat"] == "conditionnel"
    assert p2["recommande"] == "higgsfield"
    assert p2["paid"] is False and p2["cout_estime_usd"] == 0.0


def test_runpod_refuse_sans_confirmation_ou_plafond():
    base = dict(kaggle_dispo=False, gemini_dispo=False)
    # Plafond sans confirmation : refus.
    p = fg.plan("visage photoréaliste", depense_autorisee_usd=5, **base)
    assert p["recommande"] is None
    assert "non confirmée" in _route(p, "runpod")["raison"]
    # Confirmation sans plafond : refus.
    p = fg.plan("visage photoréaliste", confirmation_depense=True,
                **base)
    assert p["recommande"] is None
    assert "plafond" in _route(p, "runpod")["raison"]
    # Confirmation + plafond insuffisant (2 h secure = 0,54 > 0,50).
    p = fg.plan("visage photoréaliste", confirmation_depense=True,
                depense_autorisee_usd=0.50, heures=2, **base)
    assert p["recommande"] is None
    assert ">" in _route(p, "runpod")["raison"]


def test_runpod_conditionnel_si_oui_explicite():
    p = fg.plan("visage photoréaliste", kaggle_dispo=False,
                gemini_dispo=False, confirmation_depense=True,
                depense_autorisee_usd=1.0, heures=2,
                runpod_tier="community")
    assert p["recommande"] == "runpod"
    assert p["etat_recommande"] == "conditionnel"
    assert p["paid"] is True and p["cout_estime_usd"] == 0.32
    assert "rien lancé" in p["execution"] and p["publie"] is False


def test_garde_fou_depense():
    assert fg.garde_fou_depense("kaggle", 0.0)["autorise"] is True
    assert fg.garde_fou_depense("runpod", 0.27)["autorise"] is False
    assert fg.garde_fou_depense(
        "higgsfield", None, depense_autorisee_usd=99,
        confirmation_depense=True)["autorise"] is False
    assert fg.garde_fou_depense(
        "runpod", 0.27, depense_autorisee_usd=0.27,
        confirmation_depense=True)["autorise"] is True


def test_doctor_ok_sans_secret():
    d = fg.doctor()
    assert d["ok"] is True and d["paid"] is False
    assert d["paid_par_defaut"] is False
    assert all(d["checks"].values())
    # Présence seulement : aucune valeur de clé dans la sortie.
    assert isinstance(d["environnement_local"]["runpod_api_key_presente"],
                      bool)
    assert "RUNPOD_API_KEY" not in str(d["environnement_local"].values())


def test_cli_plan_doctor_et_refus():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        assert fg.main(["doctor"]) == 0
        assert fg.main(["plan", "clip cartoon 2D"]) == 0
        # Refus dépense par défaut : exit 2, pas un succès déguisé.
        assert fg.main(["plan", "visage photoréaliste",
                        "--sans-kaggle", "--sans-gemini"]) == 2
    assert '"paid": false' in buf.getvalue()


def test_branche_dans_v5_status():
    src = (ROOT / "shadowx_v5.py").read_text(encoding="utf-8")
    assert "fournisseurs_gpu" in src
    assert "shadowx_fournisseurs_gpu" in src


def test_garde_fou_nan_inf_negatif_refuses():
    import math
    for cout, plafond in [(math.nan, 5), (0.27, math.nan),
                          (math.inf, math.inf), (-1, 5), (0.27, -5)]:
        r = fg.garde_fou_depense("runpod", cout,
                                 depense_autorisee_usd=plafond,
                                 confirmation_depense=True)
        assert r["autorise"] is False, (cout, plafond)
    for heures in (math.nan, math.inf, 0, -1):
        try:
            fg.cout_estime_usd("runpod", heures)
            raise AssertionError(heures)
        except ValueError:
            pass
