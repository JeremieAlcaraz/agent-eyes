# QUICKSTART — nvim-puppet pour agents IA

Guide de référence pour qu'un agent IA utilise nvim-puppet efficacement.

## Installation (une seule fois)

```bash
cd nvim-puppet && uv tool install .
```

Vérification :
```bash
nvim-puppet doctor --port 6670
# OK DOCTOR_READY = prêt
```

## Workflow de base

### 1. Vérifier l'environnement
```bash
nvim-puppet doctor --port 6670
```
Retourne 4 checks : binaire nvim, pynvim, paths inscriptibles, port disponible.
Si `DOCTOR_CHECK_FAILED` → lire le hint et corriger.

### 2. Démarrer une instance isolée
```bash
nvim-puppet start --port 6670
```
Instance headless, isolée de la config nvim utilisateur.
Idempotent : `INSTANCE_ALREADY_RUNNING` si déjà lancé.

### 3. Capturer l'état UI
```bash
nvim-puppet snapshot text --port 6670 --out snap.txt
```
Retourne la grille complète en texte. Pas de troncature.
Le hint suggère `snapshot image` si le texte est insuffisant.

### 4. Capturer en image (fallback visuel, macOS)
```bash
nvim-puppet snapshot image --port 6670 --out snap.png
```
Auto-lance WezTerm + nvim visible si `--bug-level` fourni et pas d'instance.
Sinon capture l'écran si instance déjà visible.

### 5. Arrêter l'instance
```bash
nvim-puppet stop --port 6670
```
Idempotent : `INSTANCE_ALREADY_STOPPED` si déjà arrêté.

## Scénarios de debug

```bash
# Déterministe : lance, teste, capture, arrête
nvim-puppet scenario run level1 --port 6670
nvim-puppet scenario run level2 --port 6670
nvim-puppet scenario run level3 --port 6670

# Avec rapport
nvim-puppet scenario run level2 --port 6670 --report result.json --format json
```

Codes de retour : `SCENARIO_PASSED` ou `SCENARIO_EXEC_FAILED`.

## Lancement visible (debug humain)

```bash
nvim-puppet run --bug-level 2 --port 6670
# Automatisation :
nvim-puppet run --bug-level 2 --headless --duration-ms 500 --port 6670
```

## Format de sortie

Toutes les commandes suivent le même format :

```json
{
  "ok": true,
  "code": "SNAPSHOT_SAVED",
  "message": "text snapshot saved",
  "hint": "if text snapshot is insufficient, try: nvim-puppet snapshot image ...",
  "data": { "path": "...", "bytes": 1944 },
  "context": { "run_id": "20260410T120000Z-abc123ef" }
}
```

Modes :
- défaut : humain compact (`OK/ERR code key=value...`)
- `--json` : JSON compact pour parsing
- `--json-full` : JSON avec debug (timings, paths résolus, env)

## Codes d'erreur courants

| Code | Quand | Hint |
|---|---|---|
| `NVIM_BINARY_NOT_FOUND` | nvim pas installé | Installer Neovim |
| `NVIM_RPC_CONNECT_FAILED` | Instance pas joignable | `start` d'abord |
| `NVIM_INSTANCE_NOT_FOUND` | Pas de metadata | `start` d'abord |
| `SNAPSHOT_TEXT_FAILED` | Capture texte échouée | Vérifier RPC actif |
| `SNAPSHOT_IMAGE_FAILED` | Capture image échouée | Vérifier Peekaboo + terminal visible |
| `DOCTOR_CHECK_FAILED` | Check env échoué | Lire les détails des checks |
| `PORT_IN_USE` | Port occupé | Changer `--port` |

Codes complets : `ERRORS.md`

## Isolation

Pas d'impact sur la config nvim utilisateur. Chaque profil utilise :
- `NVIM_APPNAME` dédié
- Racines XDG séparées (`~/.local/state/<profile>/...`)

Override :
```bash
nvim-puppet --profile test --xdg-state-home /tmp/nvim-state start --port 6670
```
