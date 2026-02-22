import re

SPLUNK_CONF_PATTERNS = [
    r"\[monitor://",
    r"\[tcp://",
    r"\[udp://",
    r"\[batch://",
    r"\[script://",
    r"\[fschange://",
    r"^\s*\w+\s*=",
]

def extract_real_conf_blocks(text: str):
    """
    Extract only real configuration stanzas
    """

    blocks = []
    current = []

    for line in text.splitlines():

        if re.match(r"\[.*\]", line):
            if current:
                blocks.append("\n".join(current))
                current = []
            current.append(line)
            continue

        if current:
            current.append(line)

    if current:
        blocks.append("\n".join(current))

    # keep only meaningful configs
    real_blocks = []
    for b in blocks:
        if any(re.search(p, b, re.MULTILINE) for p in SPLUNK_CONF_PATTERNS):
            real_blocks.append(b)

    return real_blocks
