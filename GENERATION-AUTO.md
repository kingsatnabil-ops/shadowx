# ShadowX — génération qualité réaliste, tout automatique

Ordre Nabil (25 déc. 2026) : « Il faut qu'il puisse générer la
qualité et tout... » Rien publié, aucun achat.

## Une commande

```bash
python3 shadowx_generate.py generate "tkchab merghibi"
python3 shadowx_generate.py auto        # cycle inbox/QC/retry/export
python3 shadowx_generate.py providers   # fournisseurs détectés
python3 shadowx_generate.py status      # doctor + stats
```

Agents : outil `shadowx_generate` (CLI/MCP/API, permission
`allow_qc`). Il ne paie et ne publie jamais.

## Boucle qualité automatique

```
demande FR/AR/darija
  -> style résolu + prompt qualité verrouillé (beats datés, négatifs)
  -> cache GO ? export 9:16 QC mesuré, coût génération 0
  -> sinon job durable idempotent + paquet fournisseur (outbox)
  -> génération réaliste : Gemini pro (1er, jugé le plus réaliste),
     Flow/Veo en secours, Wan local si installé — solde existant
  -> clip en inbox -> normalisation audio auto (-14 LUFS mesuré),
     QC mesuré Claude 0 critique / 0 majeur, planche preuve
  -> GO = cache servable à vie + export 9:16 automatique
  -> NO-GO = quarantaine + prompt corrigé automatiquement depuis
     les codes d'échec + régénération (max 3, puis failed explicite)
  -> journal, backup rotatif, STATUS à chaque cycle
```

## Durabilité / règles permanentes

- Jobs idempotents : même demande = même job, pas de double
  génération ; store atomique + verrou, journal append-only.
- Un NO-GO n'écrase jamais un GO ; quarantaine jamais servie ;
  aucun GO fabriqué (preuve réalisme sur planche requise).
- Auto-learn `generation_quality_loop` amorcé sur ordre de Nabil :
  **61 règles bloquantes, 65 événements, 0 partageable**
  (25 déc. 2026). Doctor inclut `generation_auto`.

## Limite honnête

Le photoréalisme ne sort pas du rendu local vectoriel et aucun GPU
n'est acheté : l'étape génération reste Gemini pro / Flow sur le
compte et le solde existants (navigateur parent), ou une clé API
déjà présente en variable d'environnement (présence détectée,
valeur jamais lue). Tout le reste — prompt, QC, correction,
retry, cache, export, statut — est automatique et durable dans
ShadowX. Jugement final du réalisme : Nabil.
