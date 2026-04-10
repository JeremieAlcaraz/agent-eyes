# SPEC-CLI — nvim-puppet (v1, AI-first)

## 1) Objectif

Construire un CLI léger local, optimisé pour l'usage par un agent IA (priorité: pi coding agent), pour piloter Neovim en mode isolé (headless/visible), reproduire des scénarios de debug UI, et produire des snapshots exploitables.

## 2) Principes de design

- **AI-first**: sorties courtes par défaut, actionnables, stables.
- **Token-efficient**: minimum de contexte par défaut, détails sur demande.
- **Progressive disclosure**: `--json` compact, `--json-full` complet, `--verbose` humain détaillé.
- **Snapshots textuels complets**: pas de réduction agressive du contenu écran.
- **Isolation sûre**: usage XDG/NVIM_APPNAME dédié pour ne pas polluer la config utilisateur.
- **Non-bloquant**: lifecycle asynchrone via socket RPC/pidfile quand possible.

## 3) Cible et périmètre

### Cible principale
- `pi coding agent` (et agents CLI compatibles).

### In-scope V1
- Démarrage/arrêt/status de session Neovim isolée
- Snapshot textuel complet
- Snapshot image optionnel
- Exécution de scénarios de debug (level1/level2/level3)
- Diagnostic environnement (`doctor`)

### Out-of-scope V1
- GUI dédiée
- CI/CD complète
- Marketplace/plugins avancés
- Distribution multi-plateforme “enterprise” complète

## 4) Runtime & isolation

Par défaut:
- `NVIM_APPNAME=nvim-puppet`
- `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME`, `XDG_CACHE_HOME` isolés (chemins dédiés outil)
- RPC sur `127.0.0.1:<port>` (override possible)
- socket/pidfile d'instance pour commandes async (`start/status/stop`)

Override possible via flags et variables d'environnement.

## 5) Commandes V1

## 5.1 Lifecycle

- `nvim-puppet start [--headless] [--port <n>] [--socket <path>] [--profile <name>]`
  - Lance une instance isolée Neovim (headless par défaut recommandé).
- `nvim-puppet status [--port <n> | --socket <path>]`
  - Retourne état de l'instance + metadata minimale.
- `nvim-puppet stop [--port <n> | --socket <path>]`
  - Stop propre de l'instance ciblée.

## 5.2 Exécution visible

- `nvim-puppet run [--bug-level 1|2|3] [--port <n>]`
  - Lance Neovim visible en profil isolé pour observation manuelle.

## 5.3 Snapshots

- `nvim-puppet snapshot text --out <path> [--port <n>]`
  - Capture textuelle complète de la grille UI.
- `nvim-puppet snapshot image --out <path> [options]`
  - Capture PNG optionnelle (comparaison humaine).

## 5.4 Scénarios

- `nvim-puppet scenario run <level1|level2|level3> [--report <path>] [--format json|text]`
  - Reproduit le scénario et produit un rapport pass/fail.

## 5.5 Diagnostics

- `nvim-puppet doctor [--json]`
  - Vérifie prérequis (nvim, python libs, ports, accès fichiers, profil isolé).

## 6) Contrat de sortie

- **Par défaut**: sortie humaine concise (1 à quelques lignes max).
- `--json`: structure compacte stable (machine-first).
- `--json-full`: contexte technique complet (debug avancé).
- `--verbose`: enrichit la sortie humaine (sans casser `--json`).

Voir `OUTPUT-CONTRACT.md`.

## 7) Codes d'erreur

Tous les échecs renvoient un code stable (`ERR <CODE>`) + hint actionnable.

Voir `ERRORS.md`.

## 8) Exigences de fiabilité

- Exit code POSIX: `0` succès, non-0 échec.
- Commandes idempotentes (`start` si déjà up, `stop` si déjà down, etc. avec code clair).
- Messages déterministes et parseables.
- Aucun impact involontaire sur la config nvim utilisateur.

## 9) Observabilité

- Logs compactes par défaut.
- Corrélation possible via `run_id` (dans JSON).
- Traces détaillées activables uniquement à la demande.

## 10) Sécurité locale

- Bind local par défaut (`127.0.0.1`).
- Aucun upload externe automatique.
- Paths résolus explicitement.

## 11) Packaging V1

- Implémentation recommandée: **Python** (itération rapide, réutilisation `pynvim`).
- Distribution: commande installable localement (ex: `uv tool`/`pipx`), migration possible vers binaire natif plus tard.

## 12) Definition of Done (spec)

- Commandes V1 validées
- Contrat de sortie validé
- Catalogue d'erreurs validé
- Exemples d'usage agent + humain documentés
