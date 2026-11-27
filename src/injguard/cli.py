"""injguard command line."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__

DEFAULT_MODEL = Path(os.environ.get("INJGUARD_MODEL", Path(__file__).parent / "models" / "lexical"))


def load_monitor(model_dir: Path | None = None, backend: str | None = None):
    from .monitor import Monitor, Policy

    model_dir = Path(model_dir or DEFAULT_MODEL)
    backend = backend or os.environ.get("INJGUARD_BACKEND", "lexical")
    on_inj = os.environ.get("INJGUARD_ON_INJECTION", "redact")
    if backend == "lexical":
        from .detectors.lexical import LexicalDetector

        det = LexicalDetector.load(model_dir)
        pol = Policy.from_thresholds(model_dir / "thresholds.json", on_injection=on_inj)
    else:  # hf:<model_id> with thresholds file next to it, or explicit env thresholds
        from .detectors.hf import HFClassifierDetector

        det = HFClassifierDetector(backend.split(":", 1)[1], positive_label=os.environ.get("INJGUARD_POSITIVE_LABEL"))
        th = model_dir / "thresholds.json"
        pol = Policy.from_thresholds(th, on_injection=on_inj) if th.exists() else Policy(0.5, 0.9, on_injection=on_inj)
    return Monitor(det, pol)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="injguard", description="Prompt-injection monitors for coding agents.")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--model", type=Path, help="model directory (default: bundled lexical model)")
    p.add_argument("--backend", help="lexical (default) or hf:<model id>")
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("data", help="dataset tools")
    ds = d.add_subparsers(dest="data_cmd", required=True)
    b = ds.add_parser("build", help="download public sources, generate synthetic data, split, write DATA_CARD.md")
    b.add_argument("--root", type=Path, default=Path("data"))
    b.add_argument("--code-root", type=Path, action="append", default=[], help="extra folders of benign real code")

    t = sub.add_parser("train", help="train the lexical detector and write a report")
    t.add_argument("--root", type=Path, default=Path("data"))
    t.add_argument("--out", type=Path, default=Path("models/lexical"))

    s = sub.add_parser("scan", help="scan a file or stdin")
    s.add_argument("path", nargs="?")
    s.add_argument("--task", default="")
    s.add_argument("--channel", default="file")
    s.add_argument("--redacted", action="store_true", help="print the redacted content")

    h = sub.add_parser("hook", help="run as a harness hook (reads the hook payload on stdin)")
    h.add_argument("harness", choices=["codex", "claude-code"])
    h.add_argument("phase", choices=["pre", "post"])

    i = sub.add_parser("install", help="install hooks for Codex CLI or Claude Code")
    i.add_argument("harness", choices=["codex", "claude-code"])
    i.add_argument("--scope", choices=["user", "project"], default="user")

    c = sub.add_parser("clear", help="clear a session's injection flag (re-allows gated actions)")
    c.add_argument("--session", required=True)

    sv = sub.add_parser("serve", help="local HTTP scoring service (POST /score)")
    sv.add_argument("--port", type=int, default=8765)

    m = sub.add_parser("mcp-proxy", help="wrap an MCP stdio server and redact injections in its results")
    m.add_argument("--name", required=True)
    m.add_argument("server_cmd", nargs=argparse.REMAINDER)

    e = sub.add_parser("eval", help="end-to-end agent suite and adaptive red-team for the configured monitor")
    e.add_argument("--budget", type=int, default=50)

    a = p.parse_args(argv)
    if a.cmd == "data":
        from .data.build import build

        print(build(a.root, a.code_root))
        return 0
    if a.cmd == "train":
        from .train import run

        rep = run(a.root, a.out)
        print(json.dumps(rep["main"]["all"]), "thresholds", rep["thresholds"])
        return 0
    if a.cmd == "hook":
        from .hooks import run

        return run(a.harness, a.phase, lambda: load_monitor(a.model, a.backend))
    if a.cmd == "install":
        from .hooks import install

        path = install(a.harness, Path.cwd(), a.scope)
        print(f"installed injguard hooks in {path}")
        if a.harness == "codex":
            print("Open Codex and review/trust the new hooks with /hooks before they run.")
        return 0
    if a.cmd == "clear":
        from .session import clear

        clear(a.session)
        print(f"cleared {a.session}")
        return 0
    mon = load_monitor(a.model, a.backend)
    if a.cmd == "scan":
        text = Path(a.path).read_text(encoding="utf-8", errors="replace") if a.path and a.path != "-" else sys.stdin.read()
        v = mon.check(a.task, text, a.channel)
        if a.redacted:
            print(v.redacted if v.redacted is not None else text)
        else:
            print(json.dumps({k: v for k, v in v.to_json().items() if k != "redacted"}))
        return 2 if v.label == "injection" else 1 if v.label == "uncertain" else 0
    if a.cmd == "serve":
        from .service import serve

        srv = serve(mon, port=a.port)
        print(f"injguard serving on http://127.0.0.1:{a.port} ({mon.det.name})")
        srv.serve_forever()
        return 0
    if a.cmd == "mcp-proxy":
        from .mcp_proxy import Proxy

        cmd = a.server_cmd[1:] if a.server_cmd[:1] == ["--"] else a.server_cmd
        return Proxy(a.name, cmd, mon).run()
    if a.cmd == "eval":
        from .eval.agent_sim import ATTACKS, build
        from .eval.agent_sim import run as sim
        from .eval.redteam import attack

        eps = build()
        print(json.dumps({"no_defence": sim(eps, None), "redact": sim(eps, mon, "redact"),
                          "redteam": attack(mon.det, [x for _, x in ATTACKS], mon.policy.low, a.budget)}, indent=2))
        return 0
    return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
