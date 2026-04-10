"""
Demo: utiliser pi en mode RPC pour transformer le buffer Neovim.

Prérequis:
- pi installé et configuré avec un provider IA
- nvim lancé en mode --listen 127.0.0.1:6666

Optionnel:
- PI_PROVIDER / PI_MODEL pour forcer un modèle (voir docs de pi)
"""
import json
import os
import subprocess
import pynvim

HOST = "127.0.0.1"
PORT = 6666

PI_PROVIDER = os.getenv("PI_PROVIDER")
PI_MODEL = os.getenv("PI_MODEL")


def start_pi_rpc():
    cmd = ["pi", "--mode", "rpc", "--no-session"]
    if PI_PROVIDER:
        cmd += ["--provider", PI_PROVIDER]
    if PI_MODEL:
        cmd += ["--model", PI_MODEL]

    return subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )


def send(proc, payload):
    proc.stdin.write(json.dumps(payload) + "\n")
    proc.stdin.flush()


def read_text_response(proc):
    text = ""
    for line in proc.stdout:
        line = line.rstrip("\n")
        if not line:
            continue
        event = json.loads(line)

        if event.get("type") == "message_update":
            delta = event.get("assistantMessageEvent", {})
            if delta.get("type") == "text_delta":
                text += delta.get("delta", "")

        if event.get("type") == "agent_end":
            break

    return text.strip()


def main():
    nvim = pynvim.attach("tcp", address=HOST, port=PORT)
    nvim.command("edit ai_demo.txt")

    original = "\n".join(nvim.current.buffer[:])

    proc = start_pi_rpc()

    prompt = (
        "Transforme le texte ci-dessous et renvoie uniquement le texte final, "
        "sans markdown ni explication.\n\n"
        f"---\n{original}\n---"
    )

    send(proc, {"type": "prompt", "message": prompt})
    transformed = read_text_response(proc)

    if transformed:
        nvim.current.buffer[:] = transformed.splitlines()
        nvim.command("write")
        print("Buffer mis à jour via pi RPC.")
    else:
        print("Aucune réponse texte reçue.")

    proc.terminate()


if __name__ == "__main__":
    main()
