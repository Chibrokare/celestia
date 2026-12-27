# Politique de signature de code · Code signing policy

**État : demande préparée, non déposée.** Le programme demande des preuves que le projet est déjà utilisé ; le dépôt est public depuis le 2026-12-27 (D-079). Ce document est exigé par le programme de signature gratuite de [SignPath Foundation](https://signpath.org) pour les logiciels libres. Tant que la demande n'est pas accordée, les exécutables publiés ne sont pas signés ; ils sont vérifiables par empreinte SHA-256 et attestation de provenance (`docs/VERIFICATION.md`).

Une fois la demande accordée : *Free code signing provided by [SignPath.io](https://signpath.io), certificate by [SignPath Foundation](https://signpath.org).*

## Ce qui est signé

Uniquement les exécutables Windows de CELESTIA fabriqués par le flux de travail `.github/workflows/release.yml` de ce dépôt, à partir d'une étiquette de version `vX.Y.Z`. Les bibliothèques tierces incluses (Python, Dear PyGui, pyserial) restent sous leurs licences et ne sont pas présentées comme du code de CELESTIA (`THIRD_PARTY_NOTICES.md`).

## Rôles

| Rôle | Personne | Droits |
|---|---|---|
| Auteurs | toute personne | proposer une modification (pull request) |
| Relecteurs | mainteneurs du dépôt | relire et fusionner |
| Approbateurs | mainteneurs du dépôt | approuver une demande de signature, créer une étiquette de version |

Mainteneur : Chibrokare (<https://github.com/Chibrokare>). Dépôt : <https://github.com/Chibrokare/celestia>. Chaque mainteneur protège son compte par une authentification à plusieurs facteurs.

## Vie privée

CELESTIA ne collecte ni ne transmet aucune donnée personnelle. Ses seuls échanges réseau sont des requêtes NTP (UDP 123) vers la liste fixe de serveurs de temps publics décrite dans `CONTEXT.md §4.4 bis`, qui ne contiennent aucune information sur l'utilisateur. Aucune télémétrie, aucune mise à jour automatique.

## English summary

Status: application prepared, not filed yet (the programme asks for evidence of use; the repository has been public since 2026-12-27). Only the Windows executables built by this repository's release workflow from a version tag will be signed. Roles: anyone may propose changes; repository maintainers review, merge and approve signing requests (maintainer: Chibrokare, <https://github.com/Chibrokare>; all maintainers use multi-factor authentication). Privacy: CELESTIA collects and transmits no personal data; its only network traffic is NTP requests to a fixed list of public time servers; no telemetry, no automatic update.
