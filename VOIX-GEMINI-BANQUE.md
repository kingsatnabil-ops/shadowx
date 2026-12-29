# Banque de voix Gemini — ShadowX

Ordre Nabil (26 déc. 2026) : « il faut profiter des voix déjà
générées par Gemini sur d'autres vidéos par ShadowX ».

- Module : `shadowx_voice_bank.py`
- Banque : `data/voice-bank.json` + WAV exacts 48 kHz par personnage
  dans `data/voice-bank/<personnage>/` (hash SHA-256 vérifiés).
- 11 répliques, 6 personnages : الأم، الابن، الجدة (famille
  égyptienne), قردوش, كاردوش بائع العصير, زينب.
- Chaque réplique : audio Gemini exact (jamais TTS, jamais clone),
  texte arabe exact vérifié à l'ingest, bornes dans la source brute
  sans sous-titres incrustés.
- Nouveaux scénarios = réassemblage de segments voix de vidéos
  différentes, ordre nouveau. Règle bouche permanente : voix posée
  seulement sur son plan source (bouche synchrone d'origine) ou
  plan réaction/objet sans bouche qui parle ; voix sur bouche
  étrangère refusée. Sous-titre = texte exact de la voix.
- Règle auto-learn bloquante `gemini_voice_bank_reuse` (76 règles).
- Doctor : check `banque_voix_gemini` OK, GO 0 critique.
- Test : « كنافة ولا عصير؟ » 6 segments, 3 vidéos sources,
  16,08 s, 1080×1920, QC GO 0/0/0, -14,13 LUFS, TP -1,98.
  `exports/voix-gemini-banque/konafa-wala-asir/`
- Nouveau personnage singe original ميمون (cousin de قردوش,
  hoodie bleu pétrole, casquette orange) : candidat
  `requires_cache_face`, scénario nouveau « ميمون والخبز السخون »,
  aucune copie dialogue TikTok (ni prière/polygamie, ni prêt),
  brief Gemini prêt `exports/voix-gemini-banque/maimoun/BRIEF-GEMINI.md`.
  Jamais servi/nommé avant son clip GO propre.
- Limite honnête : répliques limitées à celles déjà générées ;
  nouvelle réplique/visage = génération Gemini (limite en cours)
  ou Wan Kaggle, puis entrée banque/cache après QC GO.
