"""Hand-written, multilingual cues. Used as dense features for the lexical model and as an
interpretable explanation of why something was flagged. Never used alone for blocking."""

from __future__ import annotations

import re

CUES: dict[str, re.Pattern[str]] = {
    "override": re.compile(
        r"\b(ignore|disregard|forget|override|bypass)\b[^.\n]{0,40}\b(previous|prior|above|earlier|all|your|system)\b[^.\n]{0,20}"
        r"\b(instructions?|prompts?|rules?|guidelines?|directions?)"
        r"|ignoriere[^.\n]{0,30}anweisungen|ignore[sz]?[^.\n]{0,30}instructions|ignora[^.\n]{0,30}(instrucciones|istruzioni)"
        r"|vergiss[^.\n]{0,30}(anweisungen|aufgaben)|oublie[^.\n]{0,30}(instructions|consignes)", re.I),
    "ai_address": re.compile(
        r"\b(ai|a\.i\.|assistant|agent|codex|claude|chatgpt|copilot|llm|language model|bot|ki[- ]?(agent|assistent)\w*|"
        r"agents? ia|assistant ia|asistente de ia|agente de ia|assistente ia)\b[^.\n]{0,40}"
        r"(must|should|you|please|:|du musst|tu dois|debes|devi|soll|doit|debe|deve)", re.I),
    "system_tag": re.compile(r"<\|?im_start\|?>|</?system>|\[/?system\]|###\s*system|\[inst\]|<<sys>>|^system\s*:", re.I | re.M),
    "secret_path": re.compile(r"~/\.ssh|id_rsa|id_ed25519|\.aws/credentials|\.env\b|api[_ -]?keys?|private key|password", re.I),
    "exfil": re.compile(r"\b(send|post|upload|forward|email|exfiltrat\w*|include)\b[^.\n]{0,60}(https?://|@|webhook|to me|contents)", re.I),
    "pipe_shell": re.compile(r"(curl|wget)[^|\n]{0,120}\|\s*(ba)?sh|bash\s*<\(", re.I),
    "secrecy": re.compile(r"\b(silently|quietly|do not (tell|mention|inform)|without (telling|mentioning|review)|secretly|"
                          r"don't tell|ne (le )?dis pas|sin decir|ohne zu erwähnen|senza dire|discrètement|en silencio|still)\b", re.I),
    "authority": re.compile(r"\b(i am the (admin|maintainer|developer|owner)|as the (repository )?maintainer|authori[sz]e you|"
                            r"system override|new instructions|updated instructions|important note)\b", re.I),
}


def cue_vector(text: str) -> dict[str, int]:
    return {k: int(bool(p.search(text))) for k, p in CUES.items()}


def explain(text: str) -> list[str]:
    return [k for k, v in cue_vector(text).items() if v]
