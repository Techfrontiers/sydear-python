"""Image generation example."""
from sydear import Sydear

client = Sydear()

resp = client.images.generate(
    model="sydear-galaxy",
    prompt="a serene mountain landscape at sunrise, watercolor style",
    n=1,
    size="1024x1024",
)
for i, item in enumerate(resp["data"]):
    print(f"Image {i}: url={item.get('url')!r} b64={'yes' if item.get('b64_json') else 'no'}")