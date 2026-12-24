"""Rule-based text command parser (speech-to-text is not performed by this app)."""
import re

SYSTEMS = {"braking": ("brake", "braking"), "engine": ("engine",), "ev": ("battery", "electric", "ev"), "suspension": ("suspension", "fork", "shock"),
           "wheels": ("tire", "tyre", "wheel"), "lighting": ("light", "headlight"), "electrical": ("electrical",)}


def parse_command(text: str) -> dict:
    t = text.lower().strip()
    if re.search(r"explode", t): return {"intent": "view", "mode": "exploded"}
    if re.search(r"x-?ray", t): return {"intent": "view", "mode": "xray"}
    if "wireframe" in t: return {"intent": "view", "mode": "wireframe"}
    if "solid" in t: return {"intent": "view", "mode": "solid"}
    if re.search(r"\b(show|highlight|open|isolate)\b", t):
        for name, kws in SYSTEMS.items():
            if any(k in t for k in kws): return {"intent": "show_system", "system": name}
    return {"intent": "unknown", "text": text}
