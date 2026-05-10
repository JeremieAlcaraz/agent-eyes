# Runbook — LXC Proxmox comme node de rendering headless programmable

Ce dossier documente l'approche testée dans le container Proxmox LXC `ai-lxc`.

Objectif : obtenir des captures PNG de vrais rendus graphiques **sans GNOME, KDE, XFCE ni desktop complet**.

On utilise :

```text
LXC Debian 13
├── Xvfb          # faux écran X11 en mémoire
├── Kitty         # terminal graphique rendu dans Xvfb
├── tmux          # multiplexing / sessions terminal
├── Neovim        # UI terminal capturable
├── btop          # exemple de TUI dynamique
├── Chromium      # navigateur graphique dans Xvfb
├── scrot         # capture PNG de l'écran virtuel
├── imagemagick   # inspection / manipulation d'images
└── xdotool       # clics/clavier/souris automatisés
```

---

## 1. Container utilisé

Dans notre test :

```bash
tailscale ssh root@192.0.2.20
```

Détails :

```text
CTID: 112
Hostname: ai-lxc
Debian: 13 trixie
Tailscale IP: 192.0.2.20
LAN IP: 192.0.2.10
```

---

## 2. Bootstrap complet

Depuis ce dossier sur le Mac :

```bash
cd ./lxc-render
scp bootstrap.sh root@192.0.2.20:/root/bootstrap.sh
tailscale ssh root@192.0.2.20 'bash /root/bootstrap.sh'
```

Ou directement depuis le container si le fichier est déjà là :

```bash
bash /root/bootstrap.sh
```

Le bootstrap installe les paquets :

```bash
apt install -y \
  xvfb kitty tmux neovim scrot imagemagick x11-apps xdotool dbus-x11 \
  btop chromium fonts-firacode fonts-noto-color-emoji fonts-liberation
```

Puis il crée ces scripts :

```text
/usr/local/bin/render-btop
/usr/local/bin/render-nvim
/usr/local/bin/render-url
/usr/local/bin/render-url-click
```

---

## 3. Concept clé

Un environnement desktop classique ressemble à ça :

```text
Écran réel → serveur graphique → window manager → apps → utilisateur
```

Ici, on remplace l'écran réel par un framebuffer virtuel :

```text
Xvfb :99 → Kitty/Chromium → scrot → capture.png
```

`Xvfb` crée un écran invisible, mais réel du point de vue des apps X11.  
Les apps croient avoir un moniteur 1920x1080, et `scrot` capture ce moniteur.

---

## 4. Test manuel minimal avec Xvfb

Dans le LXC :

```bash
Xvfb :99 -screen 0 1920x1080x24 &
export DISPLAY=:99
xclock &
scrot /tmp/xclock.png
identify /tmp/xclock.png
```

Même si rien n'apparaît à l'écran, `xclock` tourne bien dans le framebuffer virtuel.

Récupération depuis le Mac :

```bash
tailscale ssh root@192.0.2.20 'base64 -w0 /tmp/xclock.png' | base64 -d > xclock.png
```

Ou via `scp` si ton accès SSH classique est configuré :

```bash
scp root@192.0.2.20:/tmp/xclock.png .
```

---

## 5. Neovim rendu dans Kitty

Commande simple :

```bash
render-nvim /tmp/nvim.png
```

Ce que fait le script :

1. démarre `Xvfb` sur `DISPLAY=:99` ;
2. force Kitty en mode X11 ;
3. lance Kitty avec Fira Code ;
4. ouvre Neovim avec une petite démo Lua ;
5. attend quelques secondes ;
6. capture l'écran virtuel avec `scrot` ;
7. nettoie les processus.

Récupération :

```bash
tailscale ssh root@192.0.2.20 'base64 -w0 /tmp/nvim.png' | base64 -d > nvim.png
```

Exemple généré dans ce dossier :

```text
./lxc-render
```

Variables utiles :

```bash
WIDTH=2560 HEIGHT=1440 WAIT=5 render-nvim /tmp/nvim-2k.png
DISPLAY_NUM=88 render-nvim /tmp/nvim-display88.png
```

---

## 6. tmux / btop rendu dans Kitty

Commande :

```bash
render-btop /tmp/btop.png
```

Ce script lance `btop` dans Kitty. C'est parfait pour vérifier les TUIs dynamiques.

Exemple généré :

```text
./lxc-render
```

### Variante tmux manuelle

Si tu veux expérimenter à la main :

```bash
Xvfb :99 -screen 0 1920x1080x24 &
export DISPLAY=:99
export KITTY_DISABLE_WAYLAND=1
export LIBGL_ALWAYS_SOFTWARE=1

kitty --override linux_display_server=x11 tmux &
```

Puis dans tmux tu peux lancer :

```bash
nvim
btop
htop
```

Et capturer :

```bash
scrot /tmp/tmux.png
```

### Variante tmux automatisée

Exemple à adapter :

```bash
Xvfb :99 -screen 0 1920x1080x24 &
export DISPLAY=:99
export KITTY_DISABLE_WAYLAND=1

tmux new-session -d -s demo 'btop'
kitty --override linux_display_server=x11 tmux attach -t demo &
sleep 4
scrot /tmp/tmux-btop.png
```

---

## 7. Chromium dans le faux écran

Commande :

```bash
render-url https://www.leboncoin.fr /tmp/leboncoin.png
```

Ce que fait `render-url` :

1. démarre `Xvfb` sur `DISPLAY=:98` ;
2. lance Chromium avec une fenêtre 1920x1080 ;
3. utilise `--no-sandbox` car on est root dans un LXC ;
4. attend le chargement ;
5. capture avec `scrot` ;
6. nettoie.

Exemple généré :

```text
./lxc-render
```

Commande avec temps d'attente plus long :

```bash
WAIT=15 render-url https://www.leboncoin.fr /tmp/leboncoin.png
```

Autre résolution :

```bash
WIDTH=1365 HEIGHT=768 render-url https://example.com /tmp/example.png
```

---

## 8. Chromium + clic automatique

Commande testée :

```bash
render-url-click https://www.leboncoin.fr /tmp/leboncoin-accepted.png
```

Ce script sert à gérer des popups/cookies ou un premier clic simple.

Par défaut :

```text
CLICK_X=1235
CLICK_Y=900
WAIT=8
AFTER_CLICK_WAIT=4
```

Dans notre test, ces coordonnées cliquaient sur le bouton `Accepter & Fermer` de Leboncoin.

Exemple généré :

```text
./lxc-render
```

Changer la position du clic :

```bash
CLICK_X=500 CLICK_Y=300 render-url-click https://example.com /tmp/click.png
```

Changer les timings :

```bash
WAIT=12 AFTER_CLICK_WAIT=6 render-url-click https://www.leboncoin.fr /tmp/leboncoin.png
```

---

## 9. Rapatrier les captures sur le Mac

Méthode robuste via Tailscale SSH + base64 :

```bash
tailscale ssh root@192.0.2.20 'base64 -w0 /tmp/leboncoin-accepted.png' \
  | base64 -d > ./lxc-render
```

Pour plusieurs captures :

```bash
mkdir -p ./lxc-render
for f in btop nvim leboncoin leboncoin-accepted; do
  tailscale ssh root@192.0.2.20 "base64 -w0 /tmp/$f.png" \
    | base64 -d > "./lxc-render"
done
```

---

## 10. Warnings connus

### DBus warnings

Kitty/Chromium peuvent afficher des erreurs du genre :

```text
Failed to connect to DBUS session bus
```

Dans notre usage, ce n'est pas bloquant : les PNG sont quand même générés.

Pourquoi ?  
Parce qu'on n'a pas de session desktop complète avec bus utilisateur, portail, notifications, etc.

### Chromium `--no-sandbox`

Chromium affiche :

```text
You are using an unsupported command-line flag: --no-sandbox
```

C'est attendu car on lance Chromium en root dans un LXC. Pour un usage de production, créer un utilisateur non-root serait préférable.

### `X connection error received`

À la fin, quand le script tue `Xvfb`, Chromium/Kitty se plaignent parfois que la connexion X11 est fermée. C'est normal pendant le nettoyage.

---

## 11. Dépannage

### L'image est noire ou vide

Augmente le temps d'attente :

```bash
WAIT=15 render-url https://example.com /tmp/example.png
```

### Le display est déjà utilisé

Change `DISPLAY_NUM` :

```bash
DISPLAY_NUM=77 render-nvim /tmp/nvim.png
DISPLAY_NUM=78 render-url https://example.com /tmp/example.png
```

Ou nettoie :

```bash
pkill -f Xvfb || true
rm -f /tmp/.X*-lock
```

### Chromium charge mal un site

Essayer :

```bash
WAIT=20 render-url https://site.tld /tmp/site.png
```

ou réduire la résolution :

```bash
WIDTH=1365 HEIGHT=768 WAIT=15 render-url https://site.tld /tmp/site.png
```

### Le clic ne tombe pas au bon endroit

Faire une première capture sans clic :

```bash
render-url https://www.leboncoin.fr /tmp/page.png
```

Observer la capture, puis ajuster :

```bash
CLICK_X=1235 CLICK_Y=900 render-url-click https://www.leboncoin.fr /tmp/page-click.png
```

---

## 12. Commandes finales utiles

Connexion au container :

```bash
tailscale ssh root@192.0.2.20
```

Neovim :

```bash
render-nvim /tmp/nvim.png
```

btop / TUI :

```bash
render-btop /tmp/btop.png
```

Chromium :

```bash
render-url https://www.leboncoin.fr /tmp/leboncoin.png
```

Chromium + clic :

```bash
render-url-click https://www.leboncoin.fr /tmp/leboncoin-accepted.png
```

Récupérer une image :

```bash
tailscale ssh root@192.0.2.20 'base64 -w0 /tmp/leboncoin-accepted.png' | base64 -d > leboncoin-accepted.png
```

---

## 13. Ce qu'on a construit

Ce n'est pas une mini VM desktop.

C'est un :

```text
node de rendering headless programmable
```

Il peut générer :

- screenshots de terminaux ;
- screenshots de Neovim ;
- screenshots de tmux ;
- screenshots de dashboards type btop ;
- screenshots de sites web avec Chromium ;
- captures après clics automatisés ;
- futures previews agents / monitoring visuel / rapports Telegram.

Le déclic important : **on peut produire du graphique sans desktop Linux complet**.
