#!/usr/bin/env python3
"""Tests ShadowX v3 — stdlib unittest, aucun réseau, aucune dépense."""
import sys, unittest
from pathlib import Path
_root=Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_root/"src" if (_root/"src").exists() else _root))
from shadowx_v2 import canonical_key, norm, classify, hit_stats
import shadowx_improve as imp
import shadowx_rights as rights

class TestCanonical(unittest.TestCase):
    def test_accent_case_stable(self):
        a,_=canonical_key("personalize",{"q":"Collier Tennis 24,99€"})
        b,_=canonical_key("personalize",{"q":"collier tennis 24 99"})
        self.assertEqual(a,b)
    def test_pure_only(self):
        self.assertEqual(classify("personalize"),"pure")
        self.assertNotEqual(classify("generate"),"pure")

class TestImprove(unittest.TestCase):
    def test_merge_short(self):
        self.assertEqual(imp.merge_short([0,0.3,5,10]),[0,5,10])
    def test_tokens_synonyms(self):
        self.assertIn("bijoux",imp.tokens("cadeaux bijou"))
        self.assertIn("promotion",imp.tokens("promo soldes"))
    def test_lookup2_miss(self):
        r=imp.lookup2("voiture electrique occasion zzqx")
        self.assertFalse(r["hit"]); self.assertFalse(r["servable"])
    def test_lookup2_hit_not_servable_without_rights(self):
        r=imp.lookup2("bijoux etrennes collier tennis")
        if r["hit"] and r["top"][0]["rights"]["status"]!="approuve":
            self.assertTrue(r["hit_bloque_droits"]); self.assertFalse(r["servable"])
    def test_quality_score(self):
        a={"width":1080,"loudness":{"lufs":-14.2},"rhythm":{"segments":4},"texts":["x"]}
        self.assertEqual(imp.quality_score(a)["score_100"],100)
    def test_audit_shape(self):
        # fixture: un clone frais GitHub n'a pas les données locales
        e={"title_fr":"x","category":"c","rights":{"status":"quarantaine"},
           "stats":{"uses":0,"reuses":0,"dedup_hits":0},"clip_pointers":[],"shared":None}
        r=imp.audit(mother_data={"entries":[e]})
        self.assertEqual(r["entries"],1); self.assertIn("missing_count",r)

class TestRights(unittest.TestCase):
    def test_unknown_blocked(self):
        c=rights.classify({"license":"","commercial":False,"modifiable":False,"sublicense":False})
        self.assertEqual(c[0],"Bloque")
    def test_export_unknown_asset_blocked(self):
        cat=rights.load_catalog()
        self.assertFalse(rights.export_check(cat,["asset-inexistant-zz"])["export_allowed"])

class TestHitStats(unittest.TestCase):
    def test_shape(self):
        s=hit_stats(); self.assertIn("weighted_hit_pct",s); self.assertIn("thresholds",s)

if __name__=="__main__": unittest.main(verbosity=2)

class TestQA(unittest.TestCase):
    def test_export_empty_blocked(self):
        self.assertFalse(rights.export_check({"assets":{}},[])["export_allowed"])
    def test_merge_short_edges(self):
        self.assertEqual(imp.merge_short([]),[]); self.assertEqual(imp.merge_short([0]),[0,0])
    def test_quality_missing_keys(self):
        self.assertIn("score_100",imp.quality_score({}))
    def test_lookup2_approved_but_blocked_not_servable(self):
        e={"title_fr":"collier tennis","category":"bijoux","keywords":["collier"],
           "template_ids":["t1"],"rights":{"status":"approuve","class":"Bloque"}}
        r=imp.lookup2("collier voiture",mother_data={"entries":[e]})
        self.assertTrue(r["hit"]); self.assertFalse(r["servable"])
    def test_audit_fixture_no_local_data(self):
        r=imp.audit(mother_data={"entries":[]}); self.assertEqual(r["entries"],0)
    def test_canonical_op_case(self):
        self.assertEqual(canonical_key("Personalize",{"q":"x"})[0],
                         canonical_key("personalize",{"q":"x"})[0])
    def test_rights_dedup_rights_update(self):
        import tempfile, os
        cat={"assets":{}}; prov=os.path.join(tempfile.mkdtemp(),"p.jsonl")
        rights.ingest(cat,"a","video",content=b"abc",rights={"license":""},prov_path=prov)
        r=rights.ingest(cat,"a","video",content=b"abc",rights={"license":"own"},prov_path=prov)
        self.assertTrue(r.get("rights_updated"))
        self.assertEqual(rights.current(cat,"a")[2]["class"],"Original")

class TestP0QA(unittest.TestCase):
    def test_agent_memo_real_result_stored_and_served(self):
        import tempfile, os
        from shadowx_v2 import agent_call, hit_stats
        td=tempfile.mkdtemp(); memo=os.path.join(td,"memo.json"); look=os.path.join(td,"look.jsonl")
        miss=agent_call("a1","personalize","collier zz",env="production",memo_path=memo,lookups_path=look)
        self.assertTrue(miss["needs_compute"]); self.assertFalse(miss["hit"])
        # sans résultat stocké, toujours miss (pas de faux hit)
        again=agent_call("a1","personalize","collier zz",env="production",memo_path=memo,lookups_path=look)
        self.assertFalse(again["hit"])
        stored=agent_call("a1","personalize","Collier ZZ",result={"template":"t-zz"},env="production",memo_path=memo,lookups_path=look)
        self.assertTrue(stored["stored"]); self.assertFalse(stored["hit"])
        hit=agent_call("a2","personalize","collier zz",env="production",memo_path=memo,lookups_path=look)
        self.assertTrue(hit["hit"]); self.assertTrue(hit["served_from_cache"])
        self.assertEqual(hit["result"],{"template":"t-zz"})
        st=hit_stats("production",lookups_path=look)
        self.assertEqual(st["hits"],1); self.assertEqual(st["lookups"],4)
    def test_hit_production_separate_from_demo(self):
        import tempfile, os, json
        from shadowx_v2 import lookup, hit_stats
        td=tempfile.mkdtemp(); look=os.path.join(td,"look.jsonl")
        lookup("personalize","demo q",True,seconds_saved=600,session="demo-analyse",env="demo",lookups_path=look)
        lookup("personalize","prod q",False,session="prod",env="production",lookups_path=look)
        # ancienne ligne démo sans env : classée démo, exclue production
        with open(look,"a") as f: f.write(json.dumps({"hit":True,"served":True,"seconds_saved":600,"session":"demo-analyse"})+"\n")
        prod=hit_stats("production",lookups_path=look)
        self.assertEqual(prod["lookups"],1); self.assertEqual(prod["hits"],0)
        self.assertEqual(prod["weighted_hit_pct"],0); self.assertEqual(prod["seconds_saved"],0)
        self.assertEqual(prod["by_env"]["demo"]["lookups"],2)
        # hit non servi (op non pure) ne compte aucune seconde
        lookup("video-structure","x",True,seconds_saved=600,session="prod",env="production",lookups_path=look)
        self.assertEqual(hit_stats("production",lookups_path=look)["seconds_saved"],0)
    def test_share_only_after_rights_approval(self):
        import tempfile, os, json
        import shadowx_mother as mother
        import shadowx_share as share_mod
        td=tempfile.mkdtemp(); mp=os.path.join(td,"mother.json"); sp=os.path.join(td,"shared.json")
        clip=os.path.join(td,"c.mp4"); open(clip,"wb").write(b"clip-zz"*50)
        reg=mother.register_generation("produit zz unique",clip,license_="own",
                                       share_consent=True,mother_path=mp,clips_dir=os.path.join(td,"clips"))
        self.assertFalse(reg["shared"]); self.assertTrue(reg["shared_pending"])
        shared=mother.share(mother.load_mother(mp),sp)
        self.assertEqual(shared["entries_count"],0)
        # entrée héritée partagée en quarantaine : filtrée à l'export partagé
        m=mother.load_mother(mp); m["entries"][0]["shared"]={"shared_id":"shared-x","contributor":"u-x","license":"shadowx-common-v1","asset":"structure_only"}
        self.assertEqual(mother.share(m,sp)["entries_count"],0)
        # approuvée : partage autorisé
        m["entries"][0]["rights"]={"class":"Original","status":"approuve","license":"own"}
        self.assertEqual(mother.share(m,sp)["entries_count"],1)
        # bibliothèque commune : template sans approbation catalogue refusé
        self.assertFalse(share_mod.rights_approved({"id":"template-zz-sans-droits"}))

import shadowx_manager as mgr
class TestManagerRouting(unittest.TestCase):
    """Routage par intention (correctif 2026-12-23) : une demande
    musique/nature ne doit plus exiger marque/prix."""
    def test_nature_hit_sans_marque_prix(self):
        job = mgr.handle(mgr.parse_request(
            "je veux une vidéo plage au crépuscule pour un slow jam, sans personnage", {}),
            do_render=False)
        self.assertEqual(job["intent"], "musique_nature")
        self.assertEqual(job["status"], "cache_hits")
        self.assertTrue(job["hits"])
        self.assertEqual(job["reuse_cost_gpu"], 0)
        self.assertNotIn("marque", job["reply"].split("coût GPU 0")[0][-20:])
    def test_ecommerce_flux_inchange(self):
        job = mgr.handle(mgr.parse_request("je veux une vidéo pour mon collier", {}),
                         do_render=False)
        self.assertEqual(job["intent"], "ecommerce")
        self.assertEqual(job["status"], "needs_info")
    def test_sans_hit_honnete(self):
        job = mgr.handle(mgr.parse_request(
            "vidéo de ski alpin sur glacier en hiver avec téléphérique", {}),
            do_render=False)
        self.assertEqual(job["status"], "no_hit")
        self.assertEqual(job["hits"], [])

import shadowx_tags as tags_mod
class TestBuildImprovements(unittest.TestCase):
    """Améliorations Grok Build 2026-12-23 : tags durs, miss journalisé."""
    def test_tags_durs_filtre_personnes_moment(self):
        idx = mgr.load_index()
        nat = [t for t in idx["templates"] if "nature-" in (t.get("parent_template") or "")]
        # Invariant, pas instantané : le cache grandit à chaque usage
        # (20 au départ, 36 le 25 déc.) — exiger le socle, pas un compte figé.
        self.assertGreaterEqual(len(nat), 20)
        for t in nat:  # descriptions + keywords DANS l'index, pas le gestionnaire
            self.assertTrue(t.get("description_fr") and t.get("keywords"))
            self.assertEqual(t["tags"]["personnes"], 0)
            self.assertEqual(t["tags"]["role_audio"], "fond-musique")
        job = mgr.handle(mgr.parse_request(
            "plage à l'aube slow jam sans personnage", {}),
            do_render=False, record=False)
        self.assertEqual(job["status"], "cache_hits")
        for h in job["hits"]:  # filtre dur moment : aucun crépuscule/nuit connu
            t = next(x for x in idx["templates"] if x["id"] == h["id"])
            self.assertIn(t["tags"]["moment"], ("aube", None))
            self.assertNotEqual(t["tags"]["personnes"], 1)
    def test_ingestion_derive_tags_keywords(self):
        t = {"id": "var-x", "title_fr": "Plage au crépuscule sans personnage",
             "category": "variante-cache", "parent_template": "bds-vol12-nature-01a"}
        tags_mod.enrich_template(t)
        self.assertEqual(t["tags"]["scene"], "plage")
        self.assertEqual(t["tags"]["moment"], "crepuscule")
        self.assertEqual(t["tags"]["personnes"], 0)
        self.assertIn("plage", t["keywords"])
    def test_miss_journalise_et_rapport_trous(self):
        import tempfile
        old = mgr.MISSES
        try:
            with tempfile.TemporaryDirectory() as d:
                mgr.MISSES = Path(d) / "misses.jsonl"
                job = mgr.handle(mgr.parse_request(
                    "vidéo de ski alpin sur glacier en hiver avec téléphérique", {}),
                    do_render=False)  # record=True : le miss doit être journalisé
                self.assertEqual(job["status"], "no_hit")
                rep = mgr.gaps_report()
                self.assertEqual(rep["misses"], 1)
                self.assertTrue(rep["tokens_manquants"])
        finally:
            mgr.MISSES = old
