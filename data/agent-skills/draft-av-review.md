# Revue brouillon : dérive A/V et silences

- name: draft-av-review
- category: qc
- source: agentic-awesome-skills
- version: 1
- status: active
- updated: 2026-12-28T18:46:24+00:00
- tags: brouillon, derive, qc, aas, astra-rendered-draft-av-review

Auditer un brouillon MP4 : dérive audio-vidéo, frames noires de raccord, silence de fin, puis passe corrective plafonnée.

Adapté de sickn33/agentic-awesome-skills, skill astra-rendered-draft-av-review (licence MIT dans l'index du 28 déc. 2026), réécrit pour ShadowX : aucun code externe installé ni exécuté, gratuit d'abord, rien publié sans feu vert du propriétaire.
Quand utiliser : après chaque rendu v1. Procédure : 1) ffprobe durées audio et vidéo séparées, écart rapporté en millisecondes ; 2) détection frames noires et silences aux raccords et en fin ; 3) loudness mesurée ; 4) correctif minimal unique (recalibrage, coupe du silence mort) sans réencoder ce qui est bon ; 5) re-contrôle complet du fichier final. Règles : ne jamais déclarer prêt sur le seul code retour, toujours le fichier mesuré.
