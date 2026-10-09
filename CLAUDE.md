# CLAUDE — Instructions spécifiques

@AGENTS.md

Les règles de `AGENTS.md` s'appliquent intégralement. Ce fichier ne contient que les compléments propres à Claude.

## Contexte à charger
- Toujours lire `MEMORY.md` avant toute proposition technique.
- Lire `CONTEXT.md §4` avant toute modification de `timesource` ou `astro`.
- Lire `CONTEXT.md §5` avant toute modification du formulaire de coordonnées ou des saisons.

## Style de réponse attendu
- Français, ton neutre et professionnel.
- Aller directement au travail ; pas de reformulation de la demande.
- En cas de doute sur une question ouverte (`MEMORY.md §2`) : proposer des choix fermés à l'utilisateur, ne pas trancher.
- Signaler clairement toute limite physique ou technique, sans l'atténuer.
- Toute proposition touchant au temps indique son effet sur l'exactitude long terme (D-009).

## Exécution
- Commandes Windows en PowerShell.
- Avant de proposer un build : vérifier la contrainte de taille (C-02).
- Ne jamais présenter une précision non mesurée comme garantie.

## Mémoire de projet
- Les décisions vivent dans `MEMORY.md`, pas dans la conversation.
- En fin de session, appliquer `AGENTS.md §5` sans attendre de demande.
