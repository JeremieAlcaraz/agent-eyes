# OUTPUT-CONTRACT — nvim-puppet (v1)

Contrat de sortie conçu pour usage IA + humain.

## 1) Modes de sortie

### 1.1 Par défaut (humain compact)

Objectif: lisible instantanément, peu de tokens.

Format:
- succès: `OK <CODE> <key=value...>` (si données utiles)
- erreur: `ERR <CODE> <message> hint="..."`

Exemple succès:
- `OK SNAPSHOT_SAVED path=training/runs/level2.txt bytes=18234 lines=24 cols=80`

Exemple erreur:
- `ERR NVIM_RPC_TIMEOUT nvim started but rpc did not become reachable in time hint="check logs and try another port"`

### 1.2 `--json` (machine compact)

Objectif: parse stable pour agent, minimum de contexte.

Schéma:
```json
{
  "ok": true,
  "code": "SNAPSHOT_SAVED",
  "message": "snapshot saved",
  "hint": null,
  "data": {},
  "context": {
    "run_id": "20260410T120000Z-abc123ef"
  }
}
```

### 1.3 `--json-full` (debug complet)

Objectif: inclure contexte technique étendu (stack, timings, paths résolus, checks).

Ajouts typiques:
- `debug.timings_ms`
- `debug.resolved_paths`
- `debug.env_subset`
- `debug.runtime`

### 1.4 `--verbose` (humain enrichi)

Objectif: plus d'explications textuelles sans changer les champs JSON.

## 2) Règles générales

- `stdout`: résultat normal (OK/ERR ou JSON).
- `stderr`: logs techniques optionnels (surtout en verbose/full).
- Exit code `0` si `ok=true`, sinon non-0.
- Un seul résultat final par commande (pas de flux bavard par défaut).

## 3) Progressive disclosure

Par défaut: minimum utile.

Niveaux:
1. défaut: court
2. `--json`: court structuré
3. `--verbose`: humain détaillé
4. `--json-full`: machine détaillé

## 4) Contrat snapshots

## 4.1 Snapshot texte
- Toujours complet (grille entière capturée).
- Pas de troncature silencieuse.
- Métadonnées minimales de sortie: path, bytes, lines, cols (si disponibles).

## 4.2 Snapshot image
- Optionnel, orienté validation humaine.
- Doit signaler backend/fenêtre cible dans `context`.

## 5) Exemples

## 5.1 `status` (défaut)
`OK INSTANCE_RUNNING port=6670 pid=12345 profile=nvim-puppet host=127.0.0.1`

## 5.2 `status --json`
```json
{
  "ok": true,
  "code": "INSTANCE_RUNNING",
  "message": "instance is running",
  "hint": null,
  "data": {
    "port": 6670,
    "pid": 12345,
    "profile": "nvim-puppet",
    "host": "127.0.0.1"
  },
  "context": {
    "run_id": "..."
  }
}
```

## 5.3 `snapshot text` erreur
`ERR SNAPSHOT_TEXT_FAILED Could not capture text snapshot hint="check RPC target and --out path"`
