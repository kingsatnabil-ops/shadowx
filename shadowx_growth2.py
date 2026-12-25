#!/usr/bin/env python3
"""ShadowX growth (2026-12-24): miss queue single-flight, perceptual dedup + quality gate,
demand radar, FR/AR -> Flow prompt compiler."""
import json, hashlib, re
from pathlib import Path
from shadowx_pro import dhash, cache_key, canonical
ROOT = Path(__file__).parent

# 1) Miss queue: same canonical request queued once (single generation)
class MissQueue:
    def __init__(self, path=None):
        self.path = Path(path or ROOT/"data"/"miss-queue.json")
        self.items = json.loads(self.path.read_text()) if self.path.exists() else {}
    def enqueue(self, request: dict):
        key = hashlib.sha256(canonical(request).encode()).hexdigest()[:20]
        if key in self.items:
            self.items[key]["demand"] += 1; self._save()
            return {"key": key, "status": "already-queued", "demand": self.items[key]["demand"]}
        self.items[key] = {"request": request, "demand": 1, "status": "pending-generation"}
        self._save(); return {"key": key, "status": "queued", "demand": 1}
    def _save(self): self.path.write_text(json.dumps(self.items, indent=1, ensure_ascii=False))

# 2) Perceptual dedup + quality gate
def dedup_check(image_path, index: dict, threshold=6):
    h = dhash(image_path)
    for name, ih in index.items():
        d = bin(h ^ int(ih)).count("1")
        if d <= threshold: return {"duplicate": True, "of": name, "distance": d}
    return {"duplicate": False, "distance": None}

def quality_gate(meta: dict):
    """meta: width,height,fps,lufs,tp,black_frames,logo_suspects"""
    fails = []
    if meta.get("width",0) < 1280: fails.append("resolution<720p")
    if meta.get("fps",0) < 24: fails.append("fps<24")
    if not (-16 <= meta.get("lufs",-99) <= -12): fails.append("loudness hors -16..-12 LUFS")
    if meta.get("tp",0) > -1.0: fails.append("true-peak>-1dBTP")
    if meta.get("black_frames",0) > 0: fails.append("frames noires")
    if meta.get("logo_suspects",0) > 3: fails.append("logo suspects>3 (QC humain)")
    return {"pass": not fails, "fails": fails}

# 3) Demand radar: rank misses by demand
def demand_radar(queue: MissQueue, top=10):
    items = sorted(queue.items.values(), key=lambda x: -x["demand"])[:top]
    return [{"demand": i["demand"], "request": i["request"]} for i in items]

# 4) Prompt compiler FR/AR -> Flow EN, pro/no-logo guards
LEX = {"voiture de luxe":"luxury car","voiture":"car","route côtière":"coastal road","route":"road",
 "coucher de soleil":"golden hour sunset","crépuscule":"dusk","plage":"beach","forêt":"forest",
 "cascade":"waterfall","ville historique":"historic old town","nuit":"night","néon":"neon lights",
 "femme élégante":"elegant woman","couple":"elegant couple","montagne":"mountains","océan":"ocean",
 "سيارة فاخرة":"luxury car","طريق ساحلي":"coastal road","غروب":"sunset","شاطئ":"beach",
 "غابة":"forest","شلال":"waterfall","مدينة تاريخية":"historic old town","ليل":"night",
 "امرأة أنيقة":"elegant woman","جبال":"mountains","بحر":"ocean"}
def compile_prompt(text: str, vertical=False):
    out = text.lower()
    for fr, en in sorted(LEX.items(), key=lambda kv: -len(kv[0])): out = out.replace(fr, en)
    ratio = "vertical 9:16" if vertical else "cinematic 16:9"
    return (f"{ratio} professional music-video clip: {out.strip()}, photorealistic, smooth tracking shot, "
            f"golden cinematic light, perfect natural people only if present, "
            f"no brand, no logo, no license plate, no text, no watermark")
