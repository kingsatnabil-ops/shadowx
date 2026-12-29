import copy, json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from shadowx_learn import (record_event, record_qc, learn, load_rules,
                           check_plan_learned, export_shareable,
                           revoke_share, performance_stats, stats)
from shadowx_qc import qc_plan
from test_shadowx_qc import GOOD


def tmp():
    d = Path(tempfile.mkdtemp())
    return d / "events.jsonl", d / "rules.json"


def test_pii_scrubbed_and_personal_fields_refused():
    ev, ru = tmp()
    r = record_event("feedback",
                     {"defect_code": "text_overlap", "severity": "critical",
                      "source": "tester",
                      "summary": "Trop de texte, contact test@example.com "
                                 "+212 6 12 34 56 78 https://example.com"},
                     user_id="alice-secret", events_path=ev, rules_path=ru)
    blob = ev.read_text()
    assert "test@example.com" not in blob and "612" not in blob
    assert "alice-secret" not in blob and "u-" in blob
    assert r["event"]["shareable"] is False  # privé par défaut
    for bad in ({"email": "a@b.com"}, {"phone": "0612"}, {"brand": "X"},
                {"champ_inconnu": 1}):
        try:
            record_event("feedback", bad, events_path=ev, rules_path=ru)
            raise AssertionError(f"champ accepté à tort: {bad}")
        except ValueError:
            pass


def test_consent_anonymized_export_and_revoke():
    ev, ru = tmp()
    record_event("feedback", {"defect_code": "safe_zone", "severity": "high",
                              "source": "tester", "summary": "Texte trop bas"},
                 consent_share=False, user_id="bob", events_path=ev, rules_path=ru)
    r = record_event("feedback", {"defect_code": "end_unclear", "severity": "high",
                                  "source": "tester", "summary": "Fin confuse"},
                     consent_share=True, user_id="bob", events_path=ev, rules_path=ru)
    out = ev.parent / "share.json"
    assert export_shareable(out, events_path=ev)["exported"] == 1
    data = json.loads(out.read_text())
    assert data["entries"][0]["contributor"].startswith("u-")
    assert "bob" not in out.read_text()
    revoke_share(r["event"]["id"], "bob", events_path=ev, rules_path=ru)
    assert export_shareable(out, events_path=ev)["exported"] == 0


def test_critical_defect_learned_and_reproduction_rejected():
    ev, ru = tmp()
    record_event("feedback",
                 {"defect_code": "visual_off_subject", "severity": "critical",
                  "source": "chatgpt", "forbidden_tag": "foret",
                  "subject_tags": ["cafe", "terrasse", "menu", "tasse"],
                  "summary": "Forêt hors sujet"},
                 events_path=ev, rules_path=ru)
    rules = load_rules(ru)
    assert len(rules) == 1 and rules[0]["blocking"] is True
    assert check_plan_learned(GOOD, rules=rules) == []
    bad = copy.deepcopy(GOOD)
    bad["scenes"][1]["visual_tags"] = ["foret", "cafe"]  # reproduction du défaut appris
    errs = check_plan_learned(bad, rules=rules)
    assert errs and "appris" in errs[0], errs
    # intégration QC : la règle apprise bloque aussi via qc_plan
    assert any("appris" in e for e in qc_plan(bad, _learned_rules_for_tests=rules))
    assert qc_plan(GOOD, _learned_rules_for_tests=rules) == []


def test_repeated_medium_promotes_single_does_not():
    ev, ru = tmp()
    payload = {"defect_code": "caption_too_long", "severity": "medium",
               "source": "tester", "max_chars": 40, "summary": "Texte long"}
    record_event("feedback", payload, events_path=ev, rules_path=ru)
    assert load_rules(ru) == []  # 1 occurrence medium : pas encore bloquant
    record_event("feedback", payload, events_path=ev, rules_path=ru)
    rules = load_rules(ru)
    assert len(rules) == 1 and rules[0]["evidence_count"] == 2
    bad = copy.deepcopy(GOOD)
    bad["scenes"][0]["text"] = "x" * 41
    assert check_plan_learned(bad, rules=rules)


def test_performance_needs_three_and_stats():
    ev, ru = tmp()
    for views in (100, 120, 110):
        record_event("performance",
                     {"defect_code": "scene_too_long", "severity": "medium",
                      "source": "platform", "format": "9:16", "theme": "modern-fr",
                      "lang": "fr", "views": views, "ctr": 0.05,
                      "retention": 0.30, "max_dur": 4.0},
                     events_path=ev, rules_path=ru)
    rules = load_rules(ru)
    assert len(rules) == 1 and rules[0]["check"] == "max_scene_dur"
    st = performance_stats(ev)
    assert st[0]["n"] == 3 and st[0]["avg_retention"] == 0.30
    assert st[0]["recommendation"]
    bad = copy.deepcopy(GOOD); bad["scenes"][0]["dur"] = 5
    assert check_plan_learned(bad, rules=rules)


def test_qc_events_learn_and_unknown_check_refused():
    ev, ru = tmp()
    record_qc(["texte: couches simultanées 'caption' + 'word' à 1.0s"],
              events_path=ev, rules_path=ru)
    assert load_rules(ru) == []  # medium QC seul : pas promu
    record_qc(["texte: couches simultanées 'caption' + 'hook' à 2.0s"],
              events_path=ev, rules_path=ru)
    rules = load_rules(ru)
    assert len(rules) == 1 and rules[0]["check"] == "max_text_layers"
    try:
        record_event("feedback",
                     {"defect_code": "x", "severity": "critical",
                      "proposed_rule": {"check": "exec_code", "params": {}}},
                     events_path=ev, rules_path=ru)
        raise AssertionError("check hors liste blanche accepté")
    except ValueError:
        pass
    assert stats(ev, ru)["learned_blocking_rules"] == 1




def test_load_rules_corrompu_fail_closed():
    ev, ru = tmp()
    ru.write_text("{corrompu", encoding="utf-8")
    try:
        load_rules(ru)
        raise AssertionError("règles corrompues acceptées en silence")
    except ValueError:
        pass


def test_record_qc_style_mappe_defaut():
    ev, ru = tmp()
    record_qc(["style action sécurité mesurée: gore dans le texte"],
              events_path=ev, rules_path=ru)
    rules = load_rules(ru)
    assert len(rules) == 1 and rules[0]["check"] == "style_action", rules
    assert rules[0]["defect_code"] == "style_action_gore"

if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("OK", n)
