"""Text-to-Speech example."""
from sydear import Sydear

client = Sydear()

audio = client.audio.speech(
    input="สวัสดีครับ นี่คือ Sydear",
    model="sydear-echo",
    response_format="mp3",
)
with open("hello.mp3", "wb") as f:
    f.write(audio)
print(f"Wrote hello.mp3 ({len(audio)} bytes)")