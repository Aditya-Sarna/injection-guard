import json, time
from pathlib import Path
from injguard.detectors.hf import HFClassifierDetector
from injguard.detectors.lexical import LexicalDetector
from injguard.detectors.cascade import Cascade
from injguard.eval.compare import compare
from injguard.eval.agent_sim import build, run as sim, ATTACKS
from injguard.eval.redteam import attack
from injguard.monitor import Monitor, Policy

t0 = time.time()
hf = HFClassifierDetector("protectai/deberta-v3-base-prompt-injection-v2", positive_label="INJECTION", device="mps", max_chars=1500)
print("loaded", round(time.time() - t0, 1), "s", flush=True)
lex = LexicalDetector.load(Path("models/lexical"))
casc = Cascade(lex, hf, 0.02, 0.6)
dets = {"lexical": lex, "protectai-deberta-v2": hf, "cascade": casc}
res = compare(dets, Path("data"), Path("models/compare.json"), val_limit=1000)
eps = build()
extra = {}
for name, d in dets.items():
    th = res[name]["thresholds"]
    pol = Policy(low=th["fpr5"], high=th["fpr1"])
    extra[name] = {"agent_sim": sim(eps, Monitor(d, pol), "redact"),
                   "redteam": attack(d, [p for _, p in ATTACKS], low=pol.low, budget=40)}
    print(name, json.dumps(extra[name]), flush=True)
extra["cascade_strong_calls"] = casc.strong_calls
Path("models/compare_e2e.json").write_text(json.dumps(extra, indent=2))
print("done", round(time.time() - t0), "s")
