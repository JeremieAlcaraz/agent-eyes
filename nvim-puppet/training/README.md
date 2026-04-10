# Training sandbox (non-destructive)

Ce dossier est isolé pour tester la pipeline de debug Neovim headless + IA.

- Rien ici ne doit modifier ta config Neovim macOS.
- Utilise les commandes `just kickstart-*` qui injectent `NVIM_APPNAME=kickstart-puppet`.
- Les bugs sont intentionnels, progressifs, et visibles dans l'UI.

## Niveaux de bugs

- `level1`: erreur runtime Lua visible dans `:messages`.
- `level2`: overlay flottant qui couvre la completion popup.
- `level3`: drift/flicker de statusline en insert mode.

## Entrée rapide

1. `BUG_LEVEL=1 just kickstart-run`
2. `:e training/fixtures/level1/broken_runtime.lua`
3. Observer l'erreur puis `:messages`
