"""Basic chat example."""
from sydear import Sydear

client = Sydear()  # uses SYDEAR_API_KEY env var

resp = client.chat.create(
    model="sydear-auto",
    messages=[{"role": "user", "content": "What is the capital of Thailand?"}],
)
print(resp["choices"][0]["message"]["content"])
print()
print("Usage:", resp.get("usage"))