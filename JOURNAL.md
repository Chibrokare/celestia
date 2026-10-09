# JOURNAL — CELESTIA

Journal de bord. Une entrée par session, la plus récente en tête. Aucune entrée n'est modifiée a posteriori.

Modèle :
```
## AAAA-MM-JJ — <titre>
- Objectif :
- Réalisé :
- Décisions : D-xxx
- Questions ouvertes / résolues : Q-xxx
- Risques : R-xxx
- Build : taille .exe (si applicable)
- Prochaine étape :
```

---

## 2026-10-09 — Arbitrages interface, mode dégradé, firmware, calibration
- Objectif : trancher les dernières questions bloquantes avant l'initialisation du dépôt.
- Réalisé : mise à jour de `MEMORY.md`, `CONTEXT.md` (§4.2, §4.3, §4.4, §4.6, §7), `AGENTS.md`, `CONVENTIONS.md` (nouvelle §5 firmware C), `README.md`, `CHANGELOG.md`.
- Décisions : D-020 (Dear PyGui), D-021 (heure de session sans RTC, sinon masquée), D-022 (firmware C, Pico SDK), D-023 (calibration PC + EEPROM).
- Questions résolues : Q-001, Q-002, Q-013, Q-014. Restent ouvertes : Q-006, Q-007, Q-009 (non bloquantes).
- Risques : nouveaux R-15 (compatibilité GPU de Dear PyGui), R-16 (divergence de calibration PC / EEPROM).
- Build : sans objet.
- Prochaine étape : initialiser le dépôt (structure, `pyproject.toml`, `LICENSE`, `firmware/CMakeLists.txt`, CI de tests), puis implémenter `astro.timescales` avec ses tests.

## 2026-10-09 — Arbitrages matériel RTC, protection, éphémérides, affichage
- Objectif : trancher les questions bloquantes issues des arbitrages précédents.
- Réalisé : mise à jour de `MEMORY.md`, `CONTEXT.md` (§4.2, §4.3, §5.2, §6, §7), `AGENTS.md`, `README.md`, `CHANGELOG.md`.
- Décisions : D-016 (RP2040 USB-CDC + DS3231), D-017 (écriture RTC : NTP validé + cavalier), D-018 (éphémérides itératives haute précision), D-019 (UTC + décalage fixe).
- Questions résolues : Q-003, Q-010, Q-011, Q-012. Nouvelles : Q-013 (langage du firmware), Q-014 (stockage de la calibration).
- Risques : R-09 maîtrisé ; R-12 abaissé ; nouveaux R-13 (taille VSOP87), R-14 (décalage mal saisi).
- Build : sans objet.
- Prochaine étape : arbitrer Q-001, Q-002, Q-013, Q-014, puis initialiser le dépôt.

## 2026-10-09 — Arbitrages exactitude, échelles de temps, coordonnées
- Objectif : intégrer les arbitrages utilisateur sur la dérive, la conversion TT ↔ UTC et les saisons.
- Réalisé : refonte du modèle temporel (`CONTEXT.md §4`), spécification du formulaire de coordonnées (`§5`), mise à jour de `MEMORY.md`, `AGENTS.md`, `CLAUDE.md`, `CONVENTIONS.md`, `README.md`, `CHANGELOG.md`.
- Décisions : D-009 (exactitude long terme prioritaire), D-010 (RTC externe TCXO USB), D-011 (hiérarchie des sources), D-012 (calibration obligatoire), D-013 (TT ↔ UTC exact), D-014 (coordonnées), D-015 (GPS non retenu).
- Questions résolues : Q-004, Q-005, Q-008 ; Q-002 reformulée. Nouvelles : Q-010 (matériel RTC), Q-011 (protection en écriture), Q-012 (précision des éphémérides).
- Risques : R-01 maîtrisé si RTC présente ; R-02 requalifié ; nouveaux R-08 à R-12.
- Build : sans objet.
- Prochaine étape : arbitrer Q-010, Q-011, Q-012, Q-001, Q-003, puis initialiser le dépôt.

## 2026-10-09 — Cadrage et documentation initiale
- Objectif : établir la documentation de référence avant tout développement.
- Réalisé : rédaction de `README.md`, `CONTEXT.md`, `MEMORY.md`, `AGENTS.md`, `CLAUDE.md`, `CONVENTIONS.md`, `CHANGELOG.md`, `JOURNAL.md`. Aucune ligne de code.
- Décisions : D-001 à D-008.
- Questions ouvertes : Q-001 à Q-009.
- Risques identifiés : R-01 à R-07 ; R-01 (perte de la référence monotone au redémarrage hors ligne) est bloquant pour la promesse « indéréglable ».
- Build : sans objet.
- Prochaine étape : arbitrer Q-002, Q-003, Q-004 et Q-001, puis initialiser le dépôt (structure, `pyproject.toml`, `LICENSE`, CI de tests).
