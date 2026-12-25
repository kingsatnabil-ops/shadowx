# ShadowX — Guide testeur fondateur (gratuit, < 5 minutes si Python est déjà installé)

ShadowX est un cache vidéo local et gratuit : un clip est généré une seule
fois, mis en cache, puis réutilisé/personnalisé sans régénérer (coût GPU 0
sur un « hit »). Ce test ne coûte rien, ne demande aucun paiement et
n'envoie rien en ligne : tout tourne sur ta machine.

Dépôt officiel (code MIT) : https://github.com/kingsatnabil-ops/shadowx
Page Facebook : https://www.facebook.com/profile.php?id=61597755761453

## Temps honnête

- Python déjà installé : **3 à 5 minutes** au total (téléchargement inclus,
  selon ta connexion).
- Python pas installé : ajoute **5 à 15 minutes** pour l'installer d'abord.
- Les commandes elles-mêmes répondent en moins d'une seconde une fois
  lancées (mesuré localement : `list`, `search` et `stats` ≈ 0,1 s).

## Étapes

1. **Récupère le code** (1–2 min). Sur
   https://github.com/kingsatnabil-ops/shadowx : bouton vert « Code » →
   « Download ZIP », puis dézippe. Ou, si tu as git :
   `git clone https://github.com/kingsatnabil-ops/shadowx`
2. **Ouvre un terminal dans le dossier dézippé/cloné** (celui qui contient
   les dossiers racine, `data/`, `docs/`). Sur Windows : clic droit dans le
   dossier → « Ouvrir dans le terminal ». Sur Mac/Linux : `cd` vers le dossier.
3. **Vérifie Python** (30 s) : `python3 --version`
   (sur Windows, si `python3` ne répond pas, essaie `python --version`).
   Aucune bibliothèque à installer pour ce premier test : le premier hit
   n'utilise que la bibliothèque standard de Python.
4. **Liste le catalogue** (quelques secondes) :
   `python3 shadowx.py list`
   Tu dois voir la liste des templates du cache d'exemple.
5. **Ton premier hit** (quelques secondes) :
   `python3 shadowx.py search "bijou tennis"`
   Si la réponse se termine par `HIT cache coût GPU 0`, c'est gagné :
   ShadowX a trouvé dans sa mémoire, sans rien générer. Essaie aussi tes
   propres mots (ex. `search "produit"`, `search "nature"`).
6. **(Optionnel) Compteurs et demande en langage naturel** :
   `python3 shadowx.py stats`
   `python3 shadowx_manager.py ask "video produit, marque MaBoutique, prix 29,99 €"`
7. **Retour d'expérience** (2 min) : réponds aux 8 questions de
   `FORMULAIRE-RETOUR.md` et renvoie-les là où tu nous as écrit
   (commentaire ou message sur la Page Facebook ci-dessus).

### Limite honnête de ce premier test

Le dépôt public contient le code et un index d'exemple, **pas les clips
vidéo** (données privées hors dépôt). Le premier hit ci-dessus prouve la
recherche dans le cache. La personnalisation vidéo complète
(`personalize`, export MP4) demande en plus un clip local, `ffmpeg` et la
bibliothèque Pillow : c'est l'étape suivante, pas requise pour être
testeur fondateur. Il n'y a pas encore d'installateur ni d'interface
graphique : aujourd'hui, c'est la ligne de commande ci-dessus.

## Si ça bloque — 3 pannes fréquentes

1. **`python3 : commande introuvable` / « n'est pas reconnu »**
   Python n'est pas installé ou pas dans le PATH. Installe Python 3 depuis
   python.org (sur Windows, coche « Add Python to PATH » pendant
   l'installation), ferme puis rouvre le terminal, réessaie l'étape 3.
   Sur Windows, `python` remplace souvent `python3` dans toutes les commandes.
2. **`No such file or directory: src/shadowx.py`**
   Tu n'es pas dans le bon dossier (souvent un niveau trop haut, ou dans le
   dossier qui contient le ZIP). Entre dans le dossier qui contient
   directement racine, `data/` et `README.md`, puis relance la commande.
   Astuce : `ls` (Mac/Linux) ou `dir` (Windows) doit montrer `src`.
3. **La recherche ne renvoie pas de HIT, ou `personalize` dit
   « Pas de clip local pour … »**
   Ce n'est pas un bug : le cache d'exemple du dépôt est petit et sans
   clips. Essaie des mots plus généraux (`produit`, `bijou`, `nature`).
   Si tu as quand même un résultat, note-le dans le formulaire : un
   « miss » documenté est un retour aussi utile qu'un hit.

## Signaler un bug (modèle à copier-coller)

```
ShadowX — rapport de bug
Système : Windows / Mac / Linux (+ version si connue)
Python : (résultat de python3 --version)
Commande lancée : (copie exacte)
Résultat attendu :
Résultat obtenu : (copie exacte du message d'erreur, en entier)
Étape du guide où ça bloque : (1 à 7)
```

Envoie ce texte là où tu nous as écrit. Ne mets aucun mot de passe, aucune
clé, aucune donnée personnelle dans le rapport : on n'en a pas besoin.

## Règles du partage (important)

- Privé par défaut : rien de ce que tu fais en local n'est envoyé nulle part.
- Le partage d'une structure dans la bibliothèque commune ne se fait
  **qu'avec ton consentement explicite** et une attestation de droits,
  de façon anonymisée (aucune marque, prix, photo ou coordonnée), et il
  est révocable.
- Droits stricts : contenu dont les droits sont inconnus = bloqué, jamais
  partagé.

---

## ملخص بالعربية

ShadowX ذاكرة فيديو محلية مجانية: يُولّد المقطع مرة واحدة، يُحفظ، ثم
يُعاد استعماله دون توليد جديد. الاختبار مجاني تماماً وكل شيء يعمل على
جهازك، لا يُرسل أي شيء إلى الإنترنت.

1. حمّل الكود من https://github.com/kingsatnabil-ops/shadowx
   (زر «Code» ثم «Download ZIP») وفكّ الضغط.
2. افتح الطرفية (Terminal) داخل المجلد الذي يحتوي على racine.
3. تحقق من بايثون: `python3 --version` (في ويندوز جرّب `python`).
4. اعرض القائمة: `python3 shadowx.py list`
5. أول «hit»: `python3 shadowx.py search "bijou tennis"`
   إذا ظهر `HIT cache coût GPU 0` فقد نجحت.
6. أجب عن أسئلة `FORMULAIRE-RETOUR.md` وأرسلها إلينا.

الوقت الصادق: 3–5 دقائق إذا كان بايثون مثبتاً، وإلا أضف 5–15 دقيقة
لتثبيته. ملاحظة: المستودع يحتوي الكود وفهرساً تجريبياً بدون مقاطع
فيديو؛ التخصيص الكامل خطوة لاحقة. المشاركة لا تتم إلا بموافقتك
الصريحة وبشكل مجهول الهوية، والمحتوى مجهول الحقوق محظور دائماً.
صفحة فيسبوك: https://www.facebook.com/profile.php?id=61597755761453

---

## English summary

ShadowX is a free local video cache: a clip is generated once, cached,
then reused/personalized without regenerating (GPU cost 0 on a "hit").
Testing is free, nothing is uploaded, everything runs on your machine.

1. Download the code from https://github.com/kingsatnabil-ops/shadowx
   (green "Code" button → "Download ZIP") and unzip it.
2. Open a terminal inside the folder that contains racine.
3. Check Python: `python3 --version` (on Windows, try `python`).
4. List the catalogue: `python3 shadowx.py list`
5. Your first hit: `python3 shadowx.py search "bijou tennis"`
   If the output ends with `HIT cache coût GPU 0`, it worked.
6. Answer the 8 questions in `FORMULAIRE-RETOUR.md` and send them back.

Honest timing: 3–5 minutes if Python is already installed, plus 5–15
minutes if you need to install it first. Note: the public repo ships the
code and a sample index without video clips; full video personalization
is a later step. Sharing only ever happens with your explicit consent,
anonymized; content with unknown rights is always blocked.
Facebook Page: https://www.facebook.com/profile.php?id=61597755761453
