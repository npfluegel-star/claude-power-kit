#!/usr/bin/env python3
"""Claude Code UserPromptSubmit hook — the AUTO-BLOOM decision (The Flower, F2).

Nick never invokes the flower. He says what he wants; the flower APPEARS when the ask is substantive. The decision of
WHETHER (and how wide) is made by the SESSION — Claude — not by a weak local model. A blind head-to-head on Nick's
real asks settled this: a qwen-7b classifier reading mined context topped out at ~51% balanced (it budded 12 of 18
asks, unable to tell "verify ambient" from a build); the strong in-session model reads the FULL live thread and calls
it far better, at zero extra cost/latency/ToS surface (it's the session already running). So this hook does NOT call a
model. It is a deterministic nudge: skip the dead-obvious trivial, and for everything else inject a short directive
that hands Claude the decision — with Nick's calibration and his standing lean: **orient toward the flower.**

The qwen path (engine.flower_trigger) is retired as the in-session decider; it remains only as the AMBIENT/unattended
fallback for surfaces where no live Claude session exists (decide later, separately).

Honest mechanic: a hook cannot dispatch subagents itself — it DIRECTS the session, which does (in-session bloom,
ToS-clean). Fully-auto by design (no confirm) — the budget ceiling + kill switch are the backstop, not a prompt.
FAILS OPEN: any error → no injection, never blocks the prompt path.
"""

import json
import sys

# Dead-obvious non-blooms: bare confirmations / one-word steers. Everything else is handed to Claude to judge (the
# lean is pro-bloom, so the skip list is deliberately SHORT — when in doubt, let the session decide, don't pre-suppress).
_SKIP = {"go", "continue", "retry", "yes", "no", "next", "ok", "stop", "y", "n", "yep", "sure", "roll",
         "keep going", "go ahead", "do it", "yeah", "nope", "k", "ship it"}

_DIRECTIVE = """[Ambient — assess the flower] Before answering, decide if this ask warrants blooming the FLOWER
(the /flower concurrent orchestration) — YOU decide, using the FULL conversation context, not just this sentence.
Nick's standing lean: **orient toward the flower** — when it's genuinely ambiguous, bloom (at least a bud) rather
than not.

  • full  → substantive build/design/overhaul, or continuing/kicking off real multi-part build work
            (even when phrased tersely — read the thread: "run a new batch", "make it to the end", "overhaul X").
  • bud   → one small real change (a fix, a field, a wired toggle, a single mockup), OR a genuinely ambiguous ask.
  • none  → a pure lookup / status check / question with no build / one-word confirmation / writing an email or memo.
            ONLY skip the flower when it's clearly one of these.

If bud/full: run the FLOWER on it (the /flower skill) — start_run, open petals CONCURRENTLY as background agents,
poll flower_tick, obey the STEM (kill switch + day ceiling = STOP; generator≠evaluator; branch-only; merge only on
promote_gate.admit; push/deploy never yours), close with loop_report. If none: say so in ONE line and proceed
normally."""

try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)

prompt = (data.get("prompt") or data.get("user_prompt") or "").strip()
if not prompt or prompt.lower().strip("?.! ") in _SKIP:
    sys.exit(0)                                   # dead-obvious trivial → no injection, Nick just works

print(_DIRECTIVE)
sys.exit(0)
