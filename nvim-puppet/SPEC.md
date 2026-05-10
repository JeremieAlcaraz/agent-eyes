# Spécification (version 0)

## Contexte

Neovim expose un moteur d'édition contrôlable via MessagePack-RPC. L'objectif est de tester un pilotage externe comparable à une RPA navigateur.

## Périmètre

- Démarrage d'un serveur Neovim (visible ou headless).
- Connexion d'un client RPC et exécution de commandes.
- Lecture/écriture de buffers.
- Automatisation minimale via `--remote-send`.

## Hors périmètre

- Plugin Neovim complet.
- UI/UX avancée.
- Sécurité et auth réseau avancées.

## Livrables

- README avec exemples d'usage.
- Scripts de démonstration (à venir).

## Expériences à valider

1. Connexion TCP + commande `edit`.
2. Injection de texte via `nvim.input`.
3. Lecture du buffer courant.
4. Exécution Lua via `nvim.exec_lua`.
5. Pilotage depuis un script shell.

## Critères de succès

- Les commandes RPC produisent les modifications attendues.
- Les buffers peuvent être lus et comparés à un état attendu.
- Possibilité d'exécuter les tests en mode headless.

## Notes

- L'accès réseau doit être limité à l'hôte local pour les essais.
