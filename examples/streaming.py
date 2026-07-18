"""Streaming chat example — shows how to handle SSE chunks."""
from sydear import Sydear

client = Sydear()

print("Streaming response:")
print("---")
for chunk in client.chat.stream(
    model="sydear-auto",
    messages=[{"role": "user", "content": "Write a short poem about Python"}],
):
    delta = chunk["choices"][0]["delta"].get("content", "")
    print(delta, end="", flush=True)
print("\n---")