"""
Démonstration d'une boucle "IA" minimale :
- lit le buffer
- applique une règle simple
- écrit le résultat

Remplacez la fonction `ai_transform` par un appel à un vrai modèle.
"""
import pynvim

HOST = "127.0.0.1"
PORT = 6666


def ai_transform(text: str) -> str:
    # Stub : l'IA ajoute un en-tête et renumérote les lignes
    lines = text.splitlines()
    out = ["// Résumé IA (stub)"]
    out.extend([f"// {i+1:02d} {line}" for i, line in enumerate(lines)])
    return "\n".join(out) + "\n"


nvim = pynvim.attach("tcp", address=HOST, port=PORT)

nvim.command("edit ai_demo.txt")

# Lire buffer
original = "\n".join(nvim.current.buffer[:])

# Transformer (IA)
transformed = ai_transform(original)

# Remplacer tout le buffer
nvim.current.buffer[:] = transformed.splitlines()

# Sauvegarder
nvim.command("write")

print("IA stub appliquée au buffer.")
