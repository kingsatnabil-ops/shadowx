# QC défauts visuels : revue structurée bloquante, jamais un booléen

- name: qc-defauts-visuels-bloquant
- category: technique
- source: muse
- version: 1
- status: active
- updated: 2026-12-29T01:11:28+00:00
- tags: qc, defauts-visuels, bedroom, revue, bloquant

Avant toute livraison finale humain/véhicule, revue visuelle structurée plan par plan liée à la planche contact ; yeux, mains, ceinture, route, géométrie, chronologie vérifiés ou NO-GO.

Quand l'utiliser : avant de présenter ou livrer toute vidéo finale avec humains ou véhicule (Bedroom, conduite, plage, nature). Procédure QC : 1) générer la planche contact horodatée avec shadowx_qc_defauts_visuels.contact_sheet (début/milieu/fin + chaque coupe) et la relire frame par frame ; 2) remplir visual_review plan par plan : driver_identifiable, eyes_open, gaze_on_road, hands_both_on_wheel, seatbelt_visible si intérieur, phone_or_object_in_hand, sunglasses, time_of_day, road_surface, geometry_defects, fingers_ok, face_ok, people_context_ok, angle, subject, title_present, plus reviewer, contact_sheet_sha256 et frame_times couvrant chaque plan ; 3) passer la porte shadowx_defect_solutions.evaluate (section qc_visuel_defauts) et evaluate_video pour les mesures pixels (frames noires, fondu fin, flou, dHash). Règles : qc_frames_checked=True seul ne prouve rien et bloque ; champ absent = NO-GO jamais supposé bon ; yeux fermés, regard hors route, une main, sans ceinture, téléphone en main, lunettes de soleil la nuit, route piste cyclable/plage/foule, géométrie rétroviseur/pare-brise déformée, chronologie nuit vers jour sans transition = plan régénéré gratuitement ou retiré, jamais publié ni défendu comme voulu. Limite honnête : le système mesure les pixels et force la revue, il ne voit pas les yeux tout seul ; QC GO ne vaut pas pro, verdict à Nabil.

## Exemples
- QC la version humaine Bedroom avant de la montrer
