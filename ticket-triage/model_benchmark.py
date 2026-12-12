import requests

for i in range(3):
    response = requests.post(
        "http://localhost:11434/api/chat",
        json={
            "model": "qwen3.5:4b",
            "messages": [{"role": "user", "content": "Explique o que é uma API REST."}],
            "stream": False,
            "think": False,
            "keep_alive": -1,
            "options": {"num_ctx": 4096},
        },
    )

    response.raise_for_status()
    data = response.json()

    print(f"Teste {i + 1}")
    print("Resposta do modelo:", data["response"])
