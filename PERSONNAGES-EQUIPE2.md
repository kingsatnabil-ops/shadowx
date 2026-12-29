# Personnages cache — équipe 2 (Kardouch prouvé + gardes dures)

26 déc. 2026, local, 0 €, rien publié. Fichiers touchés uniquement :
`shadowx_personnages_equipe2.py`, `tests/test_personnages_equipe2.py`,
ce document, et les preuves rendues `exports/personnages-equipe2/`.
Aucun module QC/cinetic/styles/agent/performance/doctor ni le registre
partagé n'ont été modifiés (overlay en lecture seule, testé).

## Défauts corrigés

1. **Registre périmé sur Kardouch** : `data/characters.json` dit encore
   `requires_cache_face=true`, tenue générique, pitch -3 / hue -30°
   arbitraires, alors que son sketch GO est en cache. Le module vérifie
   la preuve avant tout déblocage : rapport ingest GO, QC mesuré GO
   0 critique / 0 majeur, SHA-256 du clip == rapport
   (`fe78b8d5…c909d`), durée 7,625 s, 3 sous-titres arabes exacts,
   non publié — 8/8 contrôles vrais. Alors seulement :
   `requires_cache_face=false`, tenue réelle (casquette beige, chemise
   rayée rouge/blanc, tablier vert, stand jus d'orange), voix ancrée
   pitch 0 / rate 1,0, dialogue = réplique arabe exacte du clip.
   Preuve fausse (hash testé) = Kardouch reste bloqué.
2. **Aucune garde au rendu** : un profil `requires_cache_face`
   (Hajja Fatima, Yassine) pouvait être rendu/captionné sur un autre
   visage malgré le QC cast GO. `assert_renderable` refuse désormais
   rendu et caption pour ces profils, refuse une caption nommant un
   personnage absent, et pour Kardouch n'accepte que ses 3 répliques
   arabes exactes (voix = sous-titre). Le caractère change la
   livraison (pitch/tempo), jamais les mots incrustés.
3. **Variantes trop lâches** : bornes équipe 2 plus strictes que les
   bornes absolues (pitch ±3 demi-tons, rate 0,92–1,10, zoom ≤1,15,
   hue ±25°, saturation 0,85–1,20, contraste 0,95–1,10), clés
   inconnues / booléens / NaN / inf / traits dupliqués refusés.
   QC variantes : chaque axe doit différer de façon mesurée
   (pitch ≥1,5 ou rate ≥0,06 ; trait dominant différent ;
   hue ≥15° ou zoom ≥0,06 ; distance totale ≥1,0).
4. **Fiche générée incohérente** (générateur existant : rôle re-tiré
   dans le brief, nom pouvant collisionner avec le registre, rendu
   sur un autre visage). Nouvelle fiche déterministe par hash de
   graine : nom sans collision avec les 7 du registre ni nom protégé,
   genre/tenue/rôle cohérents entre fiche et brief, paramètres dans
   les bornes, distance mesurée vs même style, statut
   `en_attente_entree_cache`, `requires_cache_face=true`, non
   rendable, brief d'entrée cache structuré avec critères QC
   mesurables (1080×1920 24 fps, -14 ±0,5 LUFS, TP ≤ -1,5 dBTP,
   écart A/V ≤0,04 s, GO 0/0, sous-titres exacts, sha256 consigné).

## Preuves chiffrées

- Tests : **12/12** (`python3 tests/run_all.py
  tests/test_personnages_equipe2.py`, 0,1 s), dont 18 cas hors bornes
  refusés, preuve hash fausse bloquante, Hajja/Yassine bloqués,
  caption mensongère refusée, 30 graines générées dans les bornes.
- QC cast (base + 2 variantes Kardouch) : **GO 0/0** ; QC variantes
  3 axes : **GO 0/0**. Distances mesurées : base~malin-grave **2,66**
  (pitch Δ2,0, hue Δ18°, zoom Δ0,08), base~drole-vif **2,50**
  (pitch Δ2,0, rate Δ0,06, hue Δ20°), grave~vif **5,76**
  (pitch Δ4,0, rate Δ0,10, hue Δ38°).
- 2 variantes rendues depuis le clip GO de Kardouch (même tempo
  image+voix, sous-titres synchrones, zoom ancré bas pour ne jamais
  couper les sous-titres), QC mesuré `shadowx_qc_video` **GO 0/0**
  pour les deux, hashes identiques au re-rendu (déterministe) :
  - `kardouch-malin-grave` (malin/calme, pitch -2, tempo 0,96,
    zoom 1,08, hue -18°) : 1080×1920, 24 fps, 7,958 s,
    écart A/V 0,000041 s, **-13,81 LUFS**, TP -1,99 dBTP,
    silence max 0, freeze aucun, sha256 `85690d1e…da949`.
  - `kardouch-drole-vif` (bavard/drole, pitch +2, tempo 1,06,
    hue +20°, saturation 0,90) : 1080×1920, 24 fps, 7,208 s,
    écart A/V 0,000041 s, **-13,96 LUFS**, TP -1,96 dBTP,
    silence max 0, freeze aucun, sha256 `57a05790…1624`.
  - Planches relues : visages/mains propres, sous-titres arabes
    entiers et lisibles, teintes visiblement distinctes.
    Coût génération 0, rien publié.
- Fiche générée exemple (graine 7) : Nour, pâtisserie à Meknès,
  takchita vert émeraude, trait sage, pitch -3, rate 1,03,
  distance min au registre **3,09**, en attente d'entrée cache.

## Limite honnête

Aucun nouveau visage photoréaliste n'est créé par le cache : un
nouveau visage doit entrer **une fois** dans le cache en GO
(génération Gemini pro / Flow sur compte existant), ensuite ses
variantes voix/caractère/physique sont du calcul local à coût 0.
Hajja Fatima et Yassine restent bloqués tant que leur visage n'est
pas GO en cache. Le registre partagé dit toujours Kardouch
`requires_cache_face=true` : l'overlay équipe 2 le corrige en
lecture seule ; la correction durable du registre reste à faire par
le propriétaire du module personnages. Jugement réalisme final :
Nabil.

## Usage

```bash
python3 shadowx_personnages_equipe2.py            # résumé logique JSON
python3 shadowx_personnages_equipe2.py generate 7 # fiche déterministe
python3 shadowx_personnages_equipe2.py render     # 2 variantes + QC GO
```
