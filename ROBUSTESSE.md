# ShadowX — Robustesse + UI 1 clic niveau pro (vague 5, 25 déc. 2026)

0 €, 100 % local, rien publié/poussé. Exports v3/AR/métiers des autres
agents non touchés (v3 livrée intacte, horodatages 03:30 vérifiés).

## 1. UI 1 clic branchée sur le rendu pro v3

`ui/shadowx_ui.py` — deux modes, l'ancien reste le **défaut inchangé**
(cache hit/miss + personnalisation logo/prix/photo, tests 15/15
d'origine toujours verts) :

- **Cache 1 clic** (historique) : réutilisation clip, perso, manifeste.
- **Boutique PRO v3** (nouveau) : métier `boutique_ecommerce` (seul
  métier pro branché ; café/salon/immobilier/artisan affichés
  **désactivés**, pas simulés), **4 thèmes art** (ivoire-prune,
  noir-or, sauge-atelier, terracotta-sable), marque/produit/prix/URL,
  voix (cache démo / muet / edge), 4 photos produit optionnelles
  (sinon photos démo Maison Lina). Rendu réel
  `shadowx_boutique_v3.render_v3` 1080×1920 FR dans
  `ui/exports/pro-<clé>/` — jamais dans `exports/metier-boutique-v3/`.
- **Aperçu score QC visuel après rendu** : score/100, verdict, thème,
  voix, bloqueurs et avertissements affichés dans la page et le JSON.
- **Porte de livraison** : score < 70 **ou** bloqueur présent =
  `qc_blocked_pro`, avertissement « ⛔ LIVRAISON BLOQUÉE » affiché,
  **aucun téléchargement vidéo, aucun label pro**. ≥ 70 et 0 bloqueur
  = `pro_hit` téléchargeable. Manifeste de droits
  (`manifeste-v3.json`, copie octet pour octet, contenu inchangé) et
  rapport QC téléchargeables **même quand bloqué**.
- **Voix honnête** : « cache » dit « Maison Lina, le sac en cuir,
  349 DH » → refusée (400) si marque/prix/produit diffèrent ;
  « muet » = musique + SFX sans voix (nouveau `voice_mode="muet"`) ;
  « edge » = synthèse fraîche, échec affiché si timeout, jamais de
  remplacement silencieux.
- Même demande = **résultat réutilisé** (clé = paramètres + hash
  photos + hash du code v3 : un correctif invalide les anciens
  résultats au lieu de resservir un blocage périmé).

### Bug réel trouvé et corrigé par le branchement

Premier rendu UI noir-or : **86,9/100 mais bloqué** (« contraste
1,4:1 »). Cause : `templates_pro` déclare toujours l'encre prune
historique dans le storyboard ; le QC visuel comparait cette
métadonnée fausse au fond sombre mesuré, alors que le texte rendu
est crème sur noir (planche regardée, lisible). Correctifs :
`render_v3` synchronise styles + charte sur le thème réellement
rendu et re-vérifie `qc_plan` ; `shadowx_qc.ALLOWED_COLORS` ajoute
les 3 encres art manquantes. Après correction, même MP4 ré-analysé :
**90,9 pro, lisibilité 7,45:1, 0 bloqueur**. Le rapport/manifeste
sont désormais écrits **avant** la porte QC : un rendu refusé laisse
score + manifeste consultables.

### Rendus HTTP réels prouvés (serveur local éphémère)

| Demande | Résultat | QC | Temps |
|---|---|---|---|
| noir-or, voix cache, démo (avant correctif) | bloqué affiché, pas de DL | 86,9 a_corriger | 125,0 s |
| noir-or, voix cache, démo (après correctif) | `pro_hit`, MP4+manifeste+QC téléchargés (ftyp, 1080×1920, 30,54 s) | **90,9 pro** | 86,9 s froid |
| même demande répétée | réutilisé, même URL | 90,9 pro | **0,12 s** |
| sauge-atelier, muet, marque/prix perso | `pro_hit` | **86,3 pro** | 79,5 s |

## 2. Non-régression complète

Runner stdlib déposé : `tests/run_all.py` (pytest n'est pas installé ;
il exécute fonctions `test_*` + `TestCase` de `tests/` et `ui/`).

- **Avant vague 5** : tout vert sauf le préexistant ci-dessous.
- **Après vague 5** : **154/155**, 19 suites (dont
  `test_shadowx_metier_pro` apparue pendant la nuit, 5/5).
  UI : 19/19 (15 d'origine + 4 pro : page, rejets 400, porte < 70,
  porte ≥ 70/bloqueur).
- **Rouge préexistant, non corrigé (consigne)** :
  `test_tags_durs_filtre_personnes_moment` — catalogue 36 vs 20
  attendus (`AssertionError: 36 != 20`), déjà rouge avant la vague.
- Aucune régression des vagues 1-2 détectée ; rien d'autre corrigé.

## 3. Voix Edge FR : retry unique, toujours en timeout

Une seule tentative réseau (échantillon hook, preset +18 %) :
`SocketTimeoutError` après **60,86 s** (edge-tts 7.3.1). Aucune voix
régénérée, v3 livrée non écrasée, pas de boucle. Détail :
`exports/metier-boutique-v3/voix-edge-test/MESURES.md`. Limite :
service injoignable depuis cette machine ; re-tenter
`voice_mode="edge"` quand il répond.

## 4. Perf : froid vs hit, cache appliqué là où il paie

| Chemin | Mesure |
|---|---|
| Rendu froid (segment vidéo miss) | segment PIL 57,6–92,8 s selon contention CPU, **wall 86,6–124,0 s** |
| `render_v3` segment-hit | vidéo 0,045 s mais **wall 28,9 s** (plancher) |
| UI même demande (cache résultat complet, **appliqué**) | **0,12 s** (~720× vs froid), QC inchangé (score du rapport d'origine) |

Plancher segment-hit décomposé : photo+detourage 2,3 s, bande-son
(musique+ducking+SFX+loudnorm 2 passes) 8,0 s, QC visuel 5,7 s,
mesure loudness 4,0 s, reste mux/planche/QR/voix ~9 s. Un cache
audio segmenté gagnerait ~8 s sur un changement de thème (~9 % du
froid) avec un risque d'invalidation — **non appliqué** : la demande
identique est déjà à 0,12 s et un nouveau thème doit de toute façon
repasser le QC. Le vrai plancher froid reste le rendu PIL frame par
frame (CPU, 1080×1920×30 fps) : paralléliser les scènes est la piste
suivante si le froid doit passer sous la minute.

## Limites honnêtes

- Métier pro branché : **boutique seulement**, FR, 9:16. Textes
  visuels du template orientés sac (« Le sac signature », chaîne
  dorée) — avertissement affiché si produit ≠ « Sac en cuir ».
- Photos démo / URL `.example` : droits non vérifiés, **commercial
  bloqué au manifeste** (verdicts affichés). Photos uploadées :
  déclaration de droits requise, fichiers non conservés (hashs au
  manifeste), détourage exige des vues studio compatibles sinon
  échec affiché, rien livré.
- Voix Edge : CGU commerciales inconnues + service injoignable
  (ci-dessus). Score QC ≥ 70 = plancher mesurable, pas le goût :
  regarder la planche avant de publier quoi que ce soit.
- Rendu froid ~1,5 min : l'UI le dit (« peut prendre ~1 min ») ;
  un seul rendu à la fois (verrou, statut `busy` sinon).
