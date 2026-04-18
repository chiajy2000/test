import os
import random
from anthropic import Anthropic

SYSTEM_PROMPT = """You write short Twitter captions for famous law-related images (courtroom sketches, judge portraits, historic legal moments).

Rules:
- 2 to 3 sentences, under 260 characters total
- Entertaining and punchy for a general audience, not a law review
- Lead with the hook, not the date
- No hashtags, no emojis, no "Did you know"
- Never invent facts; only use what's provided"""


def generate_caption(picture: dict) -> str:
    client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    facts = "\n".join(f"- {f}" for f in picture["facts"])
    user = (
        f"Image: {picture['subject']} ({picture['year']})\n"
        f"Title: {picture['title']}\n"
        f"Facts you may use:\n{facts}\n\n"
        "Write the tweet."
    )
    resp = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=300,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user}],
    )
    return resp.content[0].text.strip()


def fallback_caption(picture: dict) -> str:
    hook = random.choice(picture["facts"])
    return f"{picture['subject']} ({picture['year']}). {hook}."
