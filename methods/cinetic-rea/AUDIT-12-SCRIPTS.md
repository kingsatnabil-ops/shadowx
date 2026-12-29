# Audit des 12 scripts Cinetic — 25 déc. 2026 (avant exécution)

Périmètre : `cinetic-studio/scripts/*.py`, 7 002 lignes, lecture
ligne à ligne (parent + 3 audits parallèles). Aucun code exécuté
avant la fin de l'audit.

## Constat commun
- Aucun `eval`/`exec`/`compile`/`pickle`/`__import__`, aucun
  `shell=True`, aucun réseau (seul `urllib.parse` pour parser).
- Tous les subprocess = listes d'args vers `ffmpeg`/`ffprobe`
  (nom nu : PATH propre requis). Aucun timeout interne : le
  wrapper ShadowX impose 600 s.
- Écritures majoritairement gardées (refus si existe, `xb`/`x`,
  temp + rename, `ffmpeg -n`).

## Verdicts par script
| Script | Verdict confiné | Point de vigilance |
|---|---|---|
| fx.py | sûr (cv2 absent ici) | tailles image à borner |
| fx_preview.py | sûr après audit stage | sortie dédiée |
| kinetic.py | sûr (skia absent ici) | lettering + polices de confiance |
| lettering.py | sûr, réserve | parseurs natifs HarfBuzz/Skia, police non fiable = confinement renforcé |
| listen.py | privé seulement | copies intégrales musique, métadonnées retirées : ne jamais partager la sortie |
| motion.py | sûr | fonctions pures mémoire |
| rhythm.py | média de confiance | pas de `-protocol_whitelist` ; `timing.csv`/`map.svg` écrasés dans `--out` |
| sound.py | sûr + backup | `library.json` remplacé ; crédit/termes déclaratifs, jamais vérifiés en ligne |
| stage.py | sûr, paramètres validés | `lufs` interpolé dans filtre loudnorm : valider numérique avant `finish` |
| study.py | sûr, chemins résolus | `metadata/read` ne résolvent pas : l'appelant doit exiger un fichier local |
| tempo.py | sûr via wrapper | dépend de study ; `--out` nouveau `.json` exigé |
| review.py | sûr via wrapper | écrase ses planches dans `--out` : dossier neuf obligatoire |

## Exécution autorisée dans ShadowX
Seuls `tempo.py` + `review.py` sont branchés, via
`shadowx_cinetic_qc.py` : fichier local uniquement (URL refusée),
dossier de sortie neuf sous `exports/cinetic-qc/`, timeout 600 s,
`--max-peak -1.5`. Verdict complémentaire, ne remplace pas le QC
mesuré ShadowX. Les 10 autres scripts restent extraits mais non
branchés (dépendances cv2/skia/uharfbuzz absentes ici, aucun
paiement/installation sans ordre).
