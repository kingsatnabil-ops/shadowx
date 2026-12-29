# ShadowX Métier — templates FR/AR + pipeline bout en bout (2026-12-25)

`shadowx_metier.py` : 5 métiers × FR/AR, 100 % local, aucun paiement,
aucune publication, aucun push, aucun asset propriétaire/CapCut.

| Métier | Template | Recherche cache |
|---|---|---|
| Café / restaurant | `templates-metier/cafe_restaurant.json` | catégorie restaurant |
| Boutique / e-commerce | `templates-metier/boutique_ecommerce.json` | e-commerce |
| Immobilier | `templates-metier/immobilier.json` | immobilier |
| Salon / beauté | `templates-metier/salon_beaute.json` | services (salon coiffure) |
| Artisan | `templates-metier/artisan.json` | e-commerce + services |

## Pipeline (demande → hit)
1. **Demande** : texte libre FR/AR (`parse_request` : métier + langue +
   prix lus dans le texte) ou requête structurée
   `{vertical, lang, brand, product, price, benefit, cta, usage}`.
   Slots absents = défauts de démo du métier, signalés (`price_source`).
2. **Recherche** : `search_templates` dans le cache local
   (`data/index.json`, 120 templates prompts — pas des clips clients,
   statut rapporté tel quel).
3. **Storyboard** : 5 scènes hook → bénéfice → prix → preuve → fin,
   durées calées sur la voix réelle (min 2,8/3/3,2/3/3,6 s).
4. **QC bloquant** (`shadowx_qc.qc_plan`, avant rendu ET avant hit) :
   1 seule couche de texte, zones sûres (marginV 320, marginR 140,
   marginL 60), prix uniquement sur la scène produit (jamais mélangé au
   lieu), fin ≥ 3,5 s marque + CTA seule, typo unique blanc + accent
   doré, grade chaud unique, écart audio/vidéo ≤ 0,10 s, loudnorm
   -14 LUFS / TP -1,5, **+ règles auto-learn apprises**
   (`data/learned-rules.json` : texte empilé, forêt hors sujet café,
   prix ambigu, zone sûre, fin confuse…).
5. **Manifeste droits** (`shadowx_timeline.check_manifest`, règle du
   mix) : visuels PIL propres, lit musical synthétisé ffmpeg, SFX ding
   ContentSkills MIT, texte/marque déclarés, voix Edge TTS =
   commercial **inconnu** → usage `commercial` bloqué tant que la voix
   n'est pas propre/licenciée (`voice_provider="propre"`), démos en
   `usage="demo-interne"` déclarée.
6. **Rendu** ffmpeg 1080×1920 30 fps : cartes géométriques propres par
   métier (aucun texte dans l'image), zoompan lent, xfade 0,4 s, ASS
   1 couche (prix doré centré sur carte produit, fin centrée), voix par
   scène cachées par contenu, ding MIT sur la scène prix, loudnorm.
7. **Hit** : clé déterministe (requête + plan + voix) dans
   `data/pro-cache/` ; 2e appel identique = hit mesuré, QC et manifeste
   revérifiés quand même.

## Usage
```bash
python3 shadowx_metier.py list
python3 shadowx_metier.py templates
# voix Edge : python avec edge-tts (optionnel, voir requirements.txt)
# boutique v2 : photos produit réelles obligatoires (voir ci-dessous),
# la démo CLI sans photo est bloquée par le QC commerce
python3 shadowx_metier.py demo --vertical cafe_restaurant --lang fr \
    --out exports/metier-demo-fr --demande "pub café, café crème 25 DH"
python3 tests/test_shadowx_metier.py
```
Chaque sortie contient : vidéo, `storyboard.json`, `manifeste.json`,
`rapport.json`, `rapport-e2e.json`, cartes, voix, frames
(ouverture/prix/fin) et vérification mesurée (flux, écart A/V,
loudness, silences, luminance frames).

## Limites honnêtes
- Visuels = cartes géométriques générées, **pas** de photo/vidéo produit
  du client : brancher les assets clients (avec manifeste) ou un clip du
  cache pour un vrai rendu commercial.
- Voix Edge TTS : service Microsoft non officiel, CGU grises en
  commercial (déclaré au manifeste, bloque l'usage commercial).
- Recherche = templates prompts du cache local, pas de génération IA
  ni de stock externe dans ce pipeline.
- Marques/produits/prix des démos = fictifs (défauts de template).

## Boutique v2 — retour ChatGPT test « Maison Lina » 4/10 (25 déc. 2026)

`shadowx_boutique.py` (délégué par `shadowx_metier` pour
`boutique_ecommerce`, FR d'abord) : 8 scènes statiques, coupes franches,
zoom 0 %. Règles **bloquantes** `shadowx_qc.qc_commerce` + 8 règles
auto-learn commerce (13 règles bloquantes au total) :

- vraie photo produit obligatoire : slot vide ou carte générée = rejet,
  >= 3 vues distinctes prouvées (sha256, >= 400 px) ;
- fiche caractéristiques >= 3 specs déclarées (jamais inventées) ;
- URL concrète + vrai QR (segno vendoré BSD, payload = URL, modules
  vérifiés sur la frame fin), CTA vague rejeté, URL `.example` de démo
  interdite en usage commercial ;
- livraison / paiement / retours / contact obligatoires, placeholders
  (06 00 00…) rejetés, scène infos dédiée ;
- logo monogramme + charte 2-3 couleurs sur toutes les scènes ;
- typographie sans blocs noirs (texte prune sur crème, BorderStyle
  opaque rejeté), animation excessive rejetée (zoom > 3 %) ;
- fin complète >= 4 s : logo, marque, produit + prix, QR, URL, CTA.

Test v2 FR régénéré : `exports/metier-boutique-v2/`
(4 vraies photos sac du workspace, droits non vérifiés = démo interne,
commercial bloqué au manifeste ; infos/URL de démo à remplacer par les
vraies conditions du client avant tout usage réel).
