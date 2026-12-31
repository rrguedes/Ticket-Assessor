"""Provision only the pinned Qwen text tokenizer before running the API."""
from hashlib import sha256
from pathlib import Path

import httpx
from tokenizers import Tokenizer

from app.config import Settings

REVISION = "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
URL = f"https://huggingface.co/Qwen/Qwen3.5-4B/resolve/{REVISION}/tokenizer.json"


def main():
    spec = Settings.model_fields["local_tokenizers"].default["qwen3.5:4b"]
    target = Path(spec["path"])
    if target.exists() and sha256(target.read_bytes()).hexdigest() == spec["sha256"]:
        print("Tokenizador já instalado.")
        return
    response = httpx.get(URL, follow_redirects=True, timeout=90)
    response.raise_for_status()
    if sha256(response.content).hexdigest() != spec["sha256"]:
        raise ValueError("SHA-256 divergente. Instalação cancelada.")
    Tokenizer.from_buffer(response.content)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".tmp")
    temporary.write_bytes(response.content)
    temporary.replace(target)
    print(f"Tokenizador verificado e instalado em {target}.")


if __name__ == "__main__":
    main()
