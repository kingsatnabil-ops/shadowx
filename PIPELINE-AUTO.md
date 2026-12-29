# ShadowX — pipeline réaliste durable + automatisation complète

Origine : 25 déc. 2026. Nabil : rendu local vectoriel pas réaliste,
« tkchab merghibi » introuvable (styles non indexés), puis
« plus pratique et réaliste et durable », « automatisation complète
durable réaliste pratique ». Rien publié, aucun achat.

## Solution retenue (pratique, réaliste, durable)

ShadowX ne génère pas le photoréalisme en local et aucun GPU n'est
acheté. Le réalisme vient de Gemini pro (compte/solde existants),
tout le reste est automatisé et durable dans ShadowX :

```
demande texte FR/AR/darija ou style
  -> index 21 styles (alias + défauts + beats Gemini)
  -> cache GO ? clip servi, coût génération 0
  -> sinon job durable + paquet outbox/ (prompt prêt à coller)
  -> génération Gemini pro (navigateur parent, seul geste externe)
  -> dépôt inbox/<job>.mp4 (+ .proof.json)
  -> run-once : planche + modèle de preuve si absente,
     normalisation audio auto (-14 LUFS mesuré, 2 passes),
     QC mesuré Claude 0 critique/0 majeur + preuve réalisme
  -> GO = cache servable à vie ; NO-GO = quarantaine + retry auto
     (max 3, backoff 5/30/120 min) puis failed explicite
  -> export 9:16 1080x1920 automatique, QC mesuré
  -> backup rotatif + STATUS.json/.md à chaque cycle
```

## Commandes

```bash
python3 shadowx_pipeline.py request "tkchab merghibi"
python3 shadowx_pipeline.py index|resolve|jobs|stats
python3 shadowx_automation.py run-once [--force]
python3 shadowx_automation.py watch --interval 60
python3 shadowx_automation.py status|backup
python3 shadowx_agent.py pipeline "tkchab merghibi"
python3 shadowx_agent.py automation
```

Agents : outils `shadowx_pipeline` + `shadowx_automation`
(CLI/MCP/API `/v1/pipeline`, `/v1/automation`, permission
`allow_qc`). Aucun outil ne génère, ne paie ni ne publie.

## Durabilité

- Jobs idempotents (même demande = même job, pas de double
  génération), store JSON atomique + verrou inter-processus,
  journal d'événements append-only.
- Cache : hit seulement si clip GO présent et hash SHA-256 intact ;
  intégrité vérifiée à chaque cycle ; un NO-GO n'écrase jamais un GO.
- Inbox archivée dans `inbox/done/` après ingest : jamais retraitée.
- Backups rotatifs `data/backups/pipeline-*.json` (7 gardés).
- Auto-learn : `pipeline_style_indexed` + `automation_durable`
  amorcés sur ordre de Nabil → **60 règles bloquantes, 64
  événements, 0 partageable** (25 déc. 2026).

## État réel au 25 déc. 2026 (19 h 42)

- 21 styles indexés, 21 beats Gemini, alias FR/AR/darija
  (« tkchab merghibi » → sketch-darija, score 115).
- Cache réalisme : 4 GO servables, 1 quarantaine, intégrité OK.
- Job `pipe-e0d2e6e006f1b9cd` (sketch darija photoréaliste)
  en attente de génération, paquet dans `exports/pipeline/outbox/`.
- Doctor GO, pipeline + automatisation inclus.

## Limite honnête

La preuve réalisme (visage/mains frame par frame sur planche)
reste un contrôle humain/agent : l'automatisation prépare planche
et modèle, elle ne fabrique jamais un GO. La génération
photoréaliste reste l'étape Gemini pro sur solde existant.
Jugement final du réalisme : Nabil.
