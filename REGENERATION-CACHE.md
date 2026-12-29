# Génération depuis cache — ShadowX (26 déc. 2026)

## Verdict : NO-GO local, honnête et chiffré
Rejets Nabil : montage famille+Kardouch (« même vidéo »), puis
composite segmentation (« C'est pas logique ça » : Kardouch géant
debout derrière la table, échelle/regards/dialogue incohérents),
puis « Même la génération n'a rien fait ».

Évaluation machine (26 déc. 2026) : 4 CPU, 7,8 Go RAM, **aucun
GPU** (`nvidia-smi` absent), ni torch ni diffusers installés,
aucun poids Wan/diffusion local. VPS Contabo : 4 vCPU, 8 Go RAM,
aucun GPU. Wan 2.2 TI2V-5B int8 prouvé seulement sur Colab T4
16 Go VRAM (~15 min, 832×480, 5,04 s, image sombre) — pas local,
identité Kardouch assise logique non prouvée. **Aucun modèle
capable pro en local : génération depuis cache = NO-GO.**
Voies réelles : Gemini pro/Flow (entrée cache GO une fois) ou
Colab T4 gratuit Wan (480p, ~15 min, à prouver identité/pose).

## Règles permanentes bloquantes
- montage != régénération ; **compositing/segmentation !=
  génération**. `shadowx_regen.classify()` refuse les étiquettes
  generation/regeneration sans 5 preuves : modèle génératif nommé,
  pixels nouveaux synthétisés, identité depuis référence cache,
  pose nouvelle générée, QC logique scène (pose assise, échelle
  famille, regards vers interlocuteurs, dialogue
  question كنافة -> réponse -> réaction, père remplacé absent).
- Segmentation + composite + re-éclairage + caméra + dialogue
  cache = étiquette « composite » seulement, jamais montrée comme
  génération. Check auto-learn `regen_not_montage`/`regen_logic`,
  défauts `compositing_called_generation`/`illogical_regeneration`.
- La vidéo `exports/regen-famille-kardouch/` est un composite
  rejeté, conservée comme preuve du défaut, pas comme génération.

Doctor : check `regen_cache`. Tests : `tests/test_shadowx_regen.py`.
