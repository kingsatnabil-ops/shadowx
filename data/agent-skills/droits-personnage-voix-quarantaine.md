# Droits personnage/voix : inconnu = quarantaine

- name: droits-personnage-voix-quarantaine
- category: qc
- source: muse-volet-c
- version: 1
- status: active
- updated: 2026-12-28T21:33:52+00:00
- tags: droits, quarantaine, qc, voix, personnage

Attester les droits d'un clip, d'un visage ou d'un segment voix avant service ; tout droit inconnu reste en quarantaine non servable.

Quand l'utiliser : entrée cache d'un clip, d'un personnage ou d'un segment voix, et avant tout service ou partage d'un asset.
Procédure :
1. Enregistrer par asset : source exacte, licence ou propriété, prompt de génération, consentement si personne réelle, hash du fichier.
2. Droits acceptés pour servir : propre, propre-agent, licence documentée compatible. Tout le reste (inconnu, absent, à vérifier) = quarantaine.
3. Un asset en quarantaine est lisible pour analyse mais jamais servi, jamais monté dans un clip livré, jamais partagé.
4. Lever la quarantaine seulement avec une attestation écrite nouvelle, jamais par ancienneté ou par ressemblance avec un asset propre.
QC bloquante : qc_plan() refuse tout plan dont les droits ne sont pas attestés (code droits_inconnus_quarantaine) ; vérifier le hash avant service.
Connaissance réécrite pour ShadowX le 28 déc. 2026 (volet C) d'après DROITS-BUILD.md et la règle droits stricts du projet ; aucun code tiers copié ni exécuté.
