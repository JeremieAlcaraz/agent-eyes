# ERRORS — nvim-puppet (v1)

Catalogue de codes d'erreur stables, orientés action.

Format humain par défaut:
- `ERR <CODE> <message court> hint="<action>"`

Format JSON:
- `ok=false`, `code`, `message`, `hint`, `context`.

## Table

| Code | Description | Hint recommandé |
|---|---|---|
| NVIM_BINARY_NOT_FOUND | `nvim` introuvable | Installer Neovim et vérifier le PATH |
| NVIM_START_FAILED | Échec au lancement Neovim | Vérifier arguments/permissions, relancer avec `--json-full` |
| NVIM_RPC_TIMEOUT | RPC inaccessible dans le délai | `nvim-puppet start --port <n>` puis retester |
| NVIM_RPC_CONNECT_FAILED | Connexion RPC refusée/échouée | Vérifier port/socket et instance active |
| NVIM_RPC_COMMAND_FAILED | Commande RPC exécutée avec erreur | Relancer avec `--json-full` pour stack/context |
| NVIM_INSTANCE_ALREADY_RUNNING | Instance déjà active pour la cible | Utiliser `status` ou changer port/socket |
| NVIM_INSTANCE_NOT_FOUND | Aucune instance trouvée | Démarrer via `start` ou corriger la cible |
| NVIM_STOP_FAILED | Impossible d'arrêter l'instance | Vérifier PID/socket, stopper manuellement si nécessaire |
| SNAPSHOT_TEXT_FAILED | Échec capture snapshot textuel | Vérifier RPC actif + droits écriture `--out` |
| SNAPSHOT_IMAGE_FAILED | Échec capture image | Vérifier backend capture/fenêtre ciblée |
| SNAPSHOT_OUTPUT_INVALID | Fichier de sortie invalide/inaccessible | Corriger path, permissions, dossier parent |
| SCENARIO_UNKNOWN | Scénario inconnu | Utiliser `level1`, `level2` ou `level3` |
| SCENARIO_EXEC_FAILED | Exécution scénario échouée | Relancer en `--json-full` et vérifier prérequis |
| DOCTOR_CHECK_FAILED | Un ou plusieurs checks doctor échouent | Lire la liste des checks en échec |
| XDG_PROFILE_INIT_FAILED | Échec init profil isolé XDG | Vérifier droits et chemins XDG |
| CONFIG_OVERRIDE_INVALID | Override config invalide | Corriger valeur/format de l'override |
| PORT_IN_USE | Port déjà occupé | Choisir un autre port |
| SOCKET_PATH_INVALID | Chemin socket invalide | Corriger le chemin et permissions |
| PERMISSION_DENIED | Permission insuffisante | Vérifier chmod/chown/path |
| INTERNAL_ERROR | Erreur interne non classifiée | Relancer avec `--json-full` et logs debug |

## Politique d'erreurs

- Les codes sont **stables** entre patch/minor.
- Ajouter un code est autorisé; renommer/supprimer un code existant est breaking.
- `message` reste court; le diagnostic étendu va dans `context` (`--json-full`).
