# Learning path — Neovim UI bug debugging (realistic)

Objectif: reproduire, observer, diagnostiquer, puis corriger des bugs UI intentionnels via une config isolée `kickstart-puppet`.

## Pré-requis

- `just setup`
- Neovim installé
- Aucune modification de ta config locale (isolation via `NVIM_APPNAME`).

## Étape 0 — Lancement isolé

```bash
BUG_LEVEL=1 just kickstart-run
```

Dans Neovim:

```vim
:PuppetBugInfo
```

## Niveau 1 — Runtime error plugin-like

1. `:e training/fixtures/level1/broken_runtime.lua`
2. Observer l'erreur Lua dans l'UI.
3. `:messages` pour récupérer la trace.
4. Capture textuelle:

```bash
PORT=6670 BUG_LEVEL=1 just kickstart-headless
PORT=6670 OUT=training/runs/level1-snapshot.txt just kickstart-snapshot
PORT=6670 just kickstart-stop
```

Succès attendu: stacktrace reproductible contenant un module manquant.

## Niveau 2 — Overlay vs completion

1. `BUG_LEVEL=2 just kickstart-run`
2. `:e training/fixtures/level2/completion_overlay.lua`
3. Aller en bas du fichier, entrer en insert, taper `vim.api.n` puis `<C-n>`.
4. Observer le menu de completion + l'overlay flottant qui le recouvre.
5. Facultatif: `:PuppetOverlayClose`

Succès attendu: bug visuel clair de placement d'overlay (collision popup/float).

## Niveau 3 — Statusline drift

1. `BUG_LEVEL=3 just kickstart-run`
2. `:e training/fixtures/level3/statusline_drift.lua`
3. Passer en insert mode et taper en continu pendant 2-3 secondes.
4. Observer la statusline qui alterne visiblement entre deux états (`[DRIFT BUG] ...`).
5. Corriger temporairement avec `:PuppetStatusFix`.

Succès attendu: comportement instable clairement visible puis neutralisable.

## Validation finale

- Les bugs sont visibles en UI (manuel) et inspectables en snapshots texte (headless).
- Le repo principal n'est pas cassé.
- Les runs sont archivés sous `training/runs/`.
