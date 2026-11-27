# Browser glue for the injguard demo (runs in Pyodide). Uses the real injguard package and bundled lexical model.
import json
from pathlib import Path

import injguard
from injguard.detectors.lexical import LexicalDetector
from injguard.heuristics import explain
from injguard.monitor import Monitor, Policy
from injguard.normalize import deobfuscate

_MODEL = Path(injguard.__file__).parent / "models" / "lexical"
_MON = Monitor(LexicalDetector.load(_MODEL), Policy.from_thresholds(_MODEL / "thresholds.json", on_injection="redact"))


def check(args):
    a = json.loads(args)
    content = a.get("content", "")[:20000]
    v = _MON.check(a.get("task", ""), content, a.get("channel", "file"))
    clean, notes = deobfuscate(content)
    return json.dumps({**v.to_json(), "low": _MON.policy.low, "high": _MON.policy.high,
                       "deobfuscated": clean if clean != content else None,
                       "all_cues": explain(clean), "version": injguard.__version__})
