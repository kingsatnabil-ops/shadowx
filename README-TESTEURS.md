# ShadowX — guide testeurs (FR · عربي · EN)

**Un clip vidéo généré une seule fois, mis en mémoire (cache), puis
personnalisé pour toi sans le régénérer.** Gratuit, open source (MIT),
100 % local : rien ne part sur un serveur, aucun compte, aucun paiement.

## C'est quoi, pour qui ?

ShadowX est une **mémoire vidéo locale**. Quand un clip existe déjà dans le
cache (un « hit »), on le réutilise et on le personnalise sur ta machine —
nom, prix, photo produit, sous-titres — **sans repayer une génération IA
et sans GPU**. Chaque utilisation peut enrichir le cache : les essais des
uns (anonymisés, avec consentement) servent ensuite aux autres.

Pour : créateurs vidéo, e-commerçants, monteurs, et toute personne qui
régénère souvent des clips qui se ressemblent.

## Installation en 3 étapes

Prérequis : **Python 3** et **ffmpeg** déjà installés sur ta machine
(l'installeur les vérifie et te dit comment les obtenir s'ils manquent ;
il ne les installe pas à ta place et ne touche jamais au système).
La seule dépendance Python du code est **Pillow** (gratuite) — voir
`requirements.txt`.

1. **Récupère le dossier** ShadowX et ouvre un terminal dedans.
2. **Vérifie** (n'écrit et n'installe rien) :
   - Linux / macOS : `./install.sh --check`
   - Windows : `install.bat --check`
3. **Installe** ce qui manque, en local uniquement :
   - Linux / macOS : `./install.sh`
   - Windows : `install.bat`

   Si Pillow est déjà présent, l'installeur ne crée rien du tout. Sinon, il
   crée un environnement local `.venv/` dans le dossier et y installe
   Pillow, rien d'autre, rien en global. Il est **idempotent** : tu peux
   le relancer sans danger.

## Premier test en 2 minutes

```bash
python3 shadowx.py list                      # le catalogue de templates
python3 shadowx.py search "bijou tennis"     # chercher un clip en cache
python3 shadowx.py stats                     # les compteurs du cache
```

(Si l'installeur a créé `.venv/`, remplace `python3` par
`.venv/bin/python` — sous Windows : `.venv\Scripts\python.exe`.
L'installeur affiche la bonne commande à la fin.)

Si `search` trouve un template, c'est un **hit** : le clip existe déjà,
personnalisation immédiate, coût de génération = 0. Sinon, c'est un
**miss** : il faudra générer le clip une première fois (voir limites),
puis il entrera au cache pour les fois suivantes.

## Interface 1 clic + Boutique PRO v3 (nouveau)

```bash
python3 ui/shadowx_ui.py        # puis http://127.0.0.1:8765/
```

Deux modes dans la page :

- **Cache 1 clic** : décris ta vidéo, ShadowX réutilise un clip du
  cache (logo/prix/photo produit en option) ou dit honnêtement
  qu'il n'y a pas de correspondance.
- **Boutique PRO v3** : rendu pro local 1080×1920 (FR) pour une
  boutique e-commerce — choix du thème (ivoire-prune, noir-or,
  sauge-atelier, terracotta-sable), marque/prix/URL, 4 photos
  produit ou photos de démo. Après le rendu, le **score QC visuel**
  s'affiche : **livraison seulement si score ≥ 70/100 et aucun
  bloqueur**, sinon avertissement bloquant et pas de téléchargement
  (pas de faux « pro »). Le manifeste de droits est toujours
  téléchargeable. Rendu froid ≈ 1,5 min, même demande répétée
  ≈ instantanée (cache).

Limites du mode pro : boutique seulement pour l'instant, textes du
template orientés sac, photos de démo = droits non vérifiés
(commercial bloqué au manifeste), voix « cache » = voix de démo
Maison Lina (sinon mode sans voix, ou synthèse Edge qui peut
échouer si le service est injoignable). Détail : `ROBUSTESSE.md`.

Tests : `python3 tests/run_all.py` (bibliothèque standard, aucun
paquet à installer).

## Chiffres réels (honnêteté obligatoire)

- Cache local de référence au **24 décembre 2026** : **120 templates,
  103 clips** (vérifiable : `python3 shadowx.py stats`). Ton installation
  démarre avec le contenu de ton dossier, qui peut différer.
- Hit de démonstration mesuré **localement : 0,05 s** (démo du
  24 décembre 2026, sur la machine de développement — ton temps variera).
- **0 utilisateur externe vérifié au 24 décembre 2026.** ShadowX cherche
  ses premiers testeurs : aucun témoignage, aucun avis client à ce jour.
  Si tu testes, tu es parmi les premiers — ton retour compte vraiment.

## Limites (à connaître avant de tester)

- **Local uniquement** : pas de site en ligne, pas de compte client, pas
  de paiement, pas d'API vidéo branchée. Tout tourne sur ta machine.
- **Un miss ne se génère pas tout seul** : générer un clip absent du cache
  passe par un outil externe (par ex. Gemini/Flow ou Wan 2.2 gratuit),
  puis on l'ingère au cache (`python3 shadowx.py ingest ...`).
  ShadowX ne dépense jamais d'argent tout seul.
- **ffmpeg requis** pour lire et personnaliser les vidéos ; sans lui,
  seuls le catalogue et la recherche fonctionnent.
- La qualité des clips en cache varie : certains sont des aperçus, pas
  des vidéos finales. Vérifie toujours le rendu avant de publier.
- Mode Boutique PRO : score QC ≥ 70 exigé pour livrer, mais un score
  ne remplace pas ton œil ; droits photos/voix à vérifier au
  manifeste avant tout usage commercial (démo = commercial bloqué).
- Droits : ne mets au cache partagé que des clips dont tu as les droits.
  Le partage est privé par défaut et demande un consentement explicite.
- `install.bat` (Windows) suit la même logique que `install.sh` mais n'a
  pas encore été testé sur une vraie machine Windows — retours bienvenus.

## FAQ courte

**C'est vraiment gratuit ?** Oui : code MIT, dépendance unique Pillow
(gratuite), ffmpeg gratuit. Aucun paiement, aucun compte.

**Mes vidéos partent-elles sur Internet ?** Non. Tout est local. Le
partage vers la bibliothèque commune est optionnel, anonymisé, et
demande ton consentement explicite.

**Il me faut un gros PC / un GPU ?** Non pour réutiliser le cache
(hit + personnalisation = CPU léger). Un GPU ne concerne que la
génération d'un clip absent, via un outil externe.

**« ffmpeg introuvable », je fais quoi ?** Linux :
`sudo apt install ffmpeg` · macOS : `brew install ffmpeg` · Windows :
`winget install Gyan.FFmpeg`. Puis relance l'installeur.

**L'installeur a créé un dossier `.venv/`, c'est quoi ?** Un environnement
Python local au dossier, qui contient Pillow. Tu peux le supprimer sans
danger ; relancer l'installeur le recréera si besoin.

**Comment je signale un bug ou un retour ?** Via le dépôt public :
https://github.com/kingsatnabil-ops/shadowx — dis ce que tu as demandé,
si c'était un hit ou un miss, et si le résultat te sert.

## Licence et attributions

- ShadowX : **licence MIT** — libre d'utilisation, de copie et de
  modification, avec mention du copyright.
- Effets sonores et idées de format adaptés de **ContentSkills
  (Blotato)**, licence MIT — attribution complète dans `THIRD_PARTY.md`,
  texte de licence dans `assets/sfx-contentskills/LICENSE-ContentSkills-MIT.txt`.

---

## ملخص بالعربية

ShadowX ذاكرة فيديو محلية مجانية ومفتوحة المصدر (MIT): يُولّد المقطع مرة
واحدة، يُحفظ في الذاكرة، ثم يُخصّص لك (الاسم، السعر، الصورة، الترجمة) دون
إعادة توليد ودون GPU. كل شيء يعمل على جهازك: لا حساب، لا دفع، لا خادم.

التثبيت في 3 خطوات: تحتاج Python 3 وffmpeg مثبّتين مسبقاً. شغّل
`./install.sh --check` للتحقق (لا يكتب شيئاً)، ثم `./install.sh` للتثبيت
المحلي (الاعتماد الوحيد هو Pillow المجاني، داخل مجلد `.venv/` المحلي فقط).
أول اختبار: `python3 shadowx.py list` ثم
`python3 shadowx.py search "bijou tennis"` ثم `python3 shadowx.py stats`.

أرقام حقيقية: الذاكرة المرجعية المحلية في 24 ديسمبر 2026 تضم 120 قالباً
و103 مقاطع؛ ضربة ذاكرة تجريبية قِيست محلياً في 0,05 ثانية؛ و**لا يوجد أي
مستخدم خارجي مؤكد حتى 24 ديسمبر 2026** — نبحث عن أول المختبرين، ولا توجد
شهادات بعد. الحدود: محلي فقط، والمقطع الغائب عن الذاكرة يحتاج توليداً
خارجياً مرة واحدة قبل دخوله الذاكرة. الترخيص MIT، مع إسناد ContentSkills
(Blotato) في `THIRD_PARTY.md`.

## English summary

ShadowX is a free, open-source (MIT) **local video memory**: a clip is
generated once, cached, then personalised for you (name, price, product
photo, subtitles) without regenerating it and without a GPU. Everything
runs on your machine — no account, no payment, no server.

Install in 3 steps: you need Python 3 and ffmpeg already installed. Run
`./install.sh --check` to verify (writes nothing), then `./install.sh`
for a local-only install (sole dependency: free Pillow, inside a local
`.venv/` folder; nothing global, safe to re-run). First test:
`python3 shadowx.py list`, `python3 shadowx.py search "bijou tennis"`,
`python3 shadowx.py stats`.

Real numbers: the reference local cache held **120 templates and 103
clips** on 24 December 2026; a demo cache hit measured **0.05 s locally**;
**0 verified external users as of 24 December 2026** — ShadowX is looking
for its first testers, and there are no testimonials yet. Limits: local
only; a clip missing from the cache must be generated once with an
external tool before it can be cached. MIT licence, with ContentSkills
(Blotato) attribution in `THIRD_PARTY.md`.
