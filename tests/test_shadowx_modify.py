import sys, unittest, json; sys.path.insert(0, ".")
from shadowx_modify import qc, SCRIPT
class T(unittest.TestCase):
    def test_go(self): self.assertEqual(qc({"pitch_semitones":2,"hue_deg":-18})["verdict"],"GO")
    def test_bounds(self): self.assertEqual(qc({"pitch_semitones":9})["verdict"],"NO-GO")
    def test_morphing(self): self.assertEqual(qc({"morphing":True})["verdict"],"NO-GO")
    def test_label(self): self.assertEqual(qc({"label":"generation"})["verdict"],"NO-GO")
    def test_lipsync(self): self.assertEqual(qc({"mouth_visible":True,"new_dialogue":True})["verdict"],"NO-GO")
    def test_script_exact(self):
        bank={s["text"] for s in json.load(open("data/voice-bank.json"))["segments"]}
        self.assertTrue(all(r["texte"] in bank for r in SCRIPT["repliques"]))
if __name__=="__main__": unittest.main()
from shadowx_modify import validate_no_duplicate_replicas, SCRIPT_V2
class TDedup(unittest.TestCase):
    def test_v2_no_dup(self): self.assertEqual(validate_no_duplicate_replicas(SCRIPT_V2["repliques"]),[])
    def test_dup_text_blocked(self): self.assertTrue(validate_no_duplicate_replicas([{"texte":"سلام!"},{"texte":"سلام"}]))
    def test_dup_voice_blocked(self): self.assertTrue(validate_no_duplicate_replicas([{"texte":"أ","voice_id":"x"},{"texte":"ب","voice_id":"x"}]))
