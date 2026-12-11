"""The site navigation agent: an LLM tool-use loop over a Browser.

The model plans and reasons (every tool call carries a `thought`); the Toolbox executes;
the CrawlPolicy enforces rules; the loop enforces budgets, keeps the context small and
records a trace of every step.
"""

import time
from dataclasses import dataclass, field
from typing import Any

from jobget.core.llm import LLMClient, LLMError
from jobget.crawl.browser import Browser
from jobget.crawl.policy import Budget, CrawlPolicy
from jobget.crawl.tools import TOOLS, SiteState, Toolbox
from jobget.extractors.llm_extract import load_prompt

AGENT_PROMPT = "site_agent_v2"
_OBS_MARK = "VISIBLE TEXT ("
MAX_INTERNAL_ERRORS = 3  # tool crashes before we stop: our bug, not the site's


@dataclass
class TraceStep:
    n: int
    tool: str
    args: dict[str, Any]
    thought: str
    result: str
    tokens: int = 0
    seconds: float = 0.0


@dataclass
class AgentRun:
    steps: list[TraceStep] = field(default_factory=list)
    tokens: int = 0
    llm_calls: int = 0
    stop_reason: str = ""


def _compact(messages: list[dict[str, Any]]) -> None:
    """Keep only the newest page observation in full; older ones are outdated anyway."""
    seen_latest = False
    for m in reversed(messages):
        if m["role"] not in ("tool", "user") or _OBS_MARK not in (m.get("content") or ""):
            continue
        if not seen_latest:
            seen_latest = True
            continue
        content = m["content"]
        head = content.split("\n\n", 1)[0]
        url = next((ln for ln in content.splitlines() if ln.startswith("URL: ")), "")
        m["content"] = f"{head}\n{url}\n[older page observation omitted]"


def run_agent(
    browser: Browser, policy: CrawlPolicy, llm: LLMClient, state: SiteState, budget: Budget
) -> AgentRun:
    tools = Toolbox(browser, policy, llm, state, budget)
    run = AgentRun()
    system = load_prompt(AGENT_PROMPT).format(want=budget.want, max_steps=budget.max_steps)
    first = browser.observe()
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system},
        {"role": "user", "content": f"Site: {state.seed}\n\nCurrent page:\n{first.render()}"},
    ]
    nudges = 0
    for n in range(1, budget.max_steps + 1):
        if run.tokens >= budget.max_tokens:
            run.stop_reason = "token budget"
            break
        _compact(messages)
        start = time.monotonic()
        try:
            turn = llm.chat(messages, TOOLS)
        except LLMError as e:
            run.stop_reason = f"llm error: {e}"
            break
        run.llm_calls += 1
        tok = turn.input_tokens + turn.output_tokens
        run.tokens += tok
        messages.append(turn.message)
        if not turn.tool_calls:
            nudges += 1
            run.steps.append(TraceStep(n, "(text)", {}, turn.content[:300], "", tok))
            if nudges > 2:
                run.stop_reason = "model stopped calling tools"
                break
            messages.append({"role": "user", "content": "Act by calling one of the tools."})
            continue
        for call in turn.tool_calls:
            thought = str(call.arguments.pop("thought", ""))
            result = tools.run(call.name, call.arguments)
            left = budget.max_steps - n
            if 0 < left <= 3 and not state.finished:
                result += (
                    f"\n\n[{left} steps left. Collected {len(state.candidates)}. "
                    "Wrap up: inspect one result and finish.]"
                )
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
            run.steps.append(
                TraceStep(
                    n,
                    call.name,
                    call.arguments,
                    thought,
                    result[:600],
                    tok,
                    round(time.monotonic() - start, 1),
                )
            )
            tok = 0  # count the turn's tokens once
            if state.finished:
                break
        if state.finished:
            run.stop_reason = "finished"
            break
        if len(state.internal_errors) >= MAX_INTERNAL_ERRORS:
            run.stop_reason = "harness error"
            break
    else:
        run.stop_reason = "step budget"
    return run
