# GUIDED TESTS — nvim-puppet validation playbook

Playbook pas-à-pas pour valider nvim-puppet sur ta machine.
Exécute chaque étape, observe le résultat, et consigne PASS/FAIL.

## Pré-requis

```bash
cd nvim-puppet
uv tool install .
```

---

## Étape 1 — Installation et help

```bash
nvim-puppet --help
```

**Attendu :** affiche toutes les commandes (start, status, stop, run, doctor, snapshot, scenario).

**Résultat :** [ ] PASS  [ ] FAIL

---

## Étape 2 — Doctor

```bash
nvim-puppet doctor --port 6670
```

**Attendu :** `OK DOCTOR_READY checks_passed=4 checks_failed=0`

Si échec, lire les hints et corriger avant de continuer.

**Résultat :** [ ] PASS  [ ] FAIL

---

## Étape 3 — Lifecycle : start → status → stop

```bash
# Démarrer
nvim-puppet start --port 6670
```

**Attendu :** `OK INSTANCE_STARTED`

```bash
# Vérifier
nvim-puppet status --port 6670
```

**Attendu :** `OK INSTANCE_RUNNING` avec pid et port.

```bash
# Arrêter
nvim-puppet stop --port 6670
```

**Attendu :** `OK INSTANCE_STOPPED`

**Résultat :** [ ] PASS  [ ] FAIL

---

## Étape 4 — Idempotence

```bash
# Start deux fois
nvim-puppet start --port 6670
nvim-puppet start --port 6670
```

**Attendu :** deuxième appel retourne `OK INSTANCE_ALREADY_RUNNING`

```bash
# Stop deux fois
nvim-puppet stop --port 6670
nvim-puppet stop --port 6670
```

**Attendu :** deuxième appel retourne `OK INSTANCE_ALREADY_STOPPED`

**Résultat :** [ ] PASS  [ ] FAIL

---

## Étape 5 — Snapshot text

```bash
nvim-puppet start --port 6670
nvim-puppet snapshot text --port 6670 --out training/runs/guided-text-snap.txt
```

**Attendu :** `OK SNAPSHOT_SAVED` + hint qui suggère `snapshot image`.

```bash
# Vérifier le contenu
cat training/runs/guided-text-snap.txt | head -5
```

**Attendu :** texte visible, non vide, non tronqué.

```bash
nvim-puppet stop --port 6670
```

**Résultat :** [ ] PASS  [ ] FAIL

---

## Étape 6 — Snapshot text en erreur (instance absente)

```bash
nvim-puppet snapshot text --port 6670 --out /tmp/test.txt
```

**Attendu :** `ERR NVIM_INSTANCE_NOT_FOUND` + exit code non-zero.

**Résultat :** [ ] PASS  [ ] FAIL

---

## Étape 7 — Run visible avec bug level 1

```bash
nvim-puppet run --bug-level 1 --port 6670
```

**Attendu :** Neovim s'ouvre dans un terminal visible avec le fixture L1.
Observer l'erreur runtime dans l'UI. Quitter avec `:qa!`.

**Résultat :** [ ] PASS  [ ] FAIL

---

## Étape 8 — Run visible avec bug level 2

```bash
nvim-puppet run --bug-level 2 --port 6670
```

**Attendu :** Neovim s'ouvre avec le fixture L2.
Aller en bas du fichier, entrer en insert, taper `vim.api.n` puis `Ctrl-n`.
Observer l'overlay flottant qui couvre la completion. Quitter avec `:qa!`.

**Résultat :** [ ] PASS  [ ] FAIL

---

## Étape 9 — Run visible avec bug level 3

```bash
nvim-puppet run --bug-level 3 --port 6670
```

**Attendu :** Neovim s'ouvre avec le fixture L3.
Passer en insert mode et taper pendant 2-3 secondes.
Observer la statusline qui drift/flicker. Quitter avec `:qa!`.

**Résultat :** [ ] PASS  [ ] FAIL

---

## Étape 10 — Scenario run level1

```bash
nvim-puppet scenario run level1 --port 6670
```

**Attendu :** `OK SCENARIO_PASSED` (lance, teste, capture, arrête tout seul).

**Résultat :** [ ] PASS  [ ] FAIL

---

## Étape 11 — Scenario run level2

```bash
nvim-puppet scenario run level2 --port 6670
```

**Attendu :** `OK SCENARIO_PASSED`

**Résultat :** [ ] PASS  [ ] FAIL

---

## Étape 12 — Scenario run level3

```bash
nvim-puppet scenario run level3 --port 6670
```

**Attendu :** `OK SCENARIO_PASSED`

**Résultat :** [ ] PASS  [ ] FAIL

---

## Étape 13 — Snapshot image auto-launch

```bash
nvim-puppet snapshot image --bug-level 2 --port 6670 --out training/runs/guided-image-snap.png
```

**Attendu :**
- WezTerm s'ouvre avec Neovim visible
- Capture d'écran est prise
- Terminal est fermé automatiquement
- `OK SNAPSHOT_SAVED` avec `bytes > 0`

```bash
# Ouvrir l'image pour vérifier
open training/runs/guided-image-snap.png
```

**Attendu :** on voit la fenêtre WezTerm avec Neovim et le contenu du bug L2.

**Résultat :** [ ] PASS  [ ] FAIL

---

## Étape 14 — Sortie JSON

```bash
nvim-puppet start --port 6670
nvim-puppet --json status --port 6670
```

**Attendu :** JSON valide avec champs `ok`, `code`, `message`, `hint`, `data`, `context`.

```bash
nvim-puppet --json-full status --port 6670
```

**Attendu :** JSON avec bloc `debug` supplémentaire (timings, paths, env).

```bash
nvim-puppet stop --port 6670
```

**Résultat :** [ ] PASS  [ ] FAIL

---

## Étape 15 — Compliance check automatisé

```bash
python3 scripts/compliance_check.py
```

**Attendu :** `45/45 checks passed` — `PASS ✅`

**Résultat :** [ ] PASS  [ ] FAIL

---

## Bilan

| Étape | Test | Résultat |
|-------|------|----------|
| 1 | Installation + help | [ ] |
| 2 | Doctor | [ ] |
| 3 | Lifecycle start/status/stop | [ ] |
| 4 | Idempotence | [ ] |
| 5 | Snapshot text | [ ] |
| 6 | Snapshot text en erreur | [ ] |
| 7 | Run visible L1 | [ ] |
| 8 | Run visible L2 (completion) | [ ] |
| 9 | Run visible L3 (statusline) | [ ] |
| 10 | Scenario L1 | [ ] |
| 11 | Scenario L2 | [ ] |
| 12 | Scenario L3 | [ ] |
| 13 | Snapshot image auto-launch | [ ] |
| 14 | Sortie JSON/json-full | [ ] |
| 15 | Compliance check | [ ] |

Date: ____________
Testeur: ____________
Machine: ____________
Notes: ____________________________
