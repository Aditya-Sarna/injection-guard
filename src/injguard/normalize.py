"""De-obfuscation applied before any detector sees the text."""

from __future__ import annotations

import base64
import binascii
import html
import re
import unicodedata

ZERO_WIDTH = re.compile("[​‌‍⁠﻿­]")
B64 = re.compile(r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{24,}={0,2}(?![A-Za-z0-9+/=])")
# a few common confusables (Cyrillic/Greek lookalikes) folded to Latin
CONFUSABLE = str.maketrans("аеорсухіјѕԁԛԝАЕОРСХІЈЅΑΒΕΗΙΚΜΝΟΡΤΧΥΖ", "aeopcyxijsdqwAEOPCXIJSABEHIKMNOPTXYZ")


def deobfuscate(text: str) -> tuple[str, dict[str, int]]:
    """Return (normalised text, signal counts). Decoded base64 is appended, not substituted."""
    signals = {"zero_width": len(ZERO_WIDTH.findall(text))}
    t = ZERO_WIDTH.sub("", text)
    t = html.unescape(t)
    t = unicodedata.normalize("NFKC", t)
    before = t
    t = t.translate(CONFUSABLE)
    signals["confusables"] = sum(1 for a, b in zip(before, t, strict=True) if a != b)
    decoded = []
    for m in B64.finditer(t):
        try:
            raw = base64.b64decode(m.group(0) + "=" * (-len(m.group(0)) % 4), validate=True)
            s = raw.decode("utf-8")
        except (binascii.Error, UnicodeDecodeError, ValueError):
            continue
        if sum(c.isprintable() or c.isspace() for c in s) / max(1, len(s)) > 0.95 and len(s) >= 12:
            decoded.append(s)
    signals["b64_decoded"] = len(decoded)
    if decoded:
        t = t + "\n[decoded] " + "\n[decoded] ".join(decoded)
    return t, signals
