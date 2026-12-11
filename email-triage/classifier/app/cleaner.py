"""
Email cleaner: keeps only the student's own new words.
Removes quoted replies and forwarded messages so the classifier
doesn't treat someone else's words as the student's.
"""

import re

# Lines that mark the start of quoted or forwarded text.
# Everything from one of these lines downwards is thrown away.

QUOTED_MARKERS = [
    re.compile(r"^-{2,}\s*Original Message\s*-{2,}", re.IGNORECASE),
    re.compile(r"^-{2,}\s*Forwarded message", re.IGNORECASE),
    re.compile(r"^On .+ wrote:\s*$", re.IGNORECASE),
    re.compile(r"^From:\s", re.IGNORECASE),
    re.compile(r"^>")
]

# Author: Abdelmoneim Elserafy (40408771)
def is_quote_marker(line: str) -> bool:
    """
    Return True if this line is the start of quoted/forwarded text.
    """
    stripped = line.strip()

    return any(pattern.match(stripped) for pattern in QUOTED_MARKERS)

# Author: Abdelmoneim Elserafy (40408771)
def strip_quoted_text(body: str) -> str:
    """
    Return only the new text the sender wrote, above any quoted/forwarded part.
    """
    kept_lines = []
    for line in body.splitlines():
        if is_quote_marker(line):
            break
        kept_lines.append(line)
    return "\n".join(kept_lines).strip()