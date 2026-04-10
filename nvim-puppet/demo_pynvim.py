import time
import pynvim

HOST = "127.0.0.1"
PORT = 6666

nvim = pynvim.attach("tcp", address=HOST, port=PORT)

# Ouvre un buffer de test
nvim.command("edit demo.txt")

# Ajoute une ligne et sauvegarde
nvim.input("o// Ligne ajoutée via pynvim<Esc>")

# Lit le buffer
lines = nvim.current.buffer[:]
print("--- buffer ---")
print("\n".join(lines))

# Exécute un petit Lua
current = nvim.exec_lua("return vim.api.nvim_get_current_line()")
print("--- current line ---")
print(current)

# Sauvegarde
nvim.command("write")

# Laisse un court délai pour voir l'effet en mode visible
time.sleep(0.5)
