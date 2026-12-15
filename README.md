# AgentHardener

**AgentHardener** is a framework-agnostic, zero-dependency Python utility suite for adding deterministic guardrails around an AI-agent runtime. It focuses on three operational failure modes: repeated tool calls, common prompt-injection signatures, and unbounded conversational context.

This is intentionally a small, auditable building block—not a complete agent-security platform and not a guarantee that an agent is safe.

## Why it exists

Agent systems can fail before a sophisticated security product is involved: a repeated tool payload burns budget or never reaches a terminal state; untrusted text attempts to override application instructions or expose hidden context; a growing conversation exceeds the provider budget or pushes important instructions out of view.

AgentHardener supplies deterministic checks at the application boundary, independent of the model provider or orchestration framework.

## Features

| Component | Purpose | Primary API |
|---|---|---|
| `LoopInterceptor` | Tracks sliding-window payload fingerprints per session and raises when repetition crosses a configured limit. | `check_loop(session_id, payload)` |
| `InjectionSanitizer` | Matches configurable, pre-compiled signatures for common override and exfiltration attempts. | `sanitize(text)` |
| `ContextPruner` | Preserves system/recent messages while trimming older history under explicit limits. | `prune(messages)` |
| `AgentHardener` | Provides one wrapper around the three controls. | `check_loop`, `sanitize_input`, `prune_context` |

## Quick start

```python
from agent_hardener import AgentHardener, AgentLoopException, PromptInjectionException

hardener = AgentHardener(max_repetitions=3, max_context_chars=12_000)
try:
    user_text = hardener.sanitize_input(user_text)
    hardener.check_loop(session_id, {"tool": tool_name, "input": tool_input})
    messages = hardener.prune_context(messages)
except PromptInjectionException:
    reject_request("Input matched a configured injection signature")
except AgentLoopException:
    stop_agent("Repeated tool payload detected")
```

Run `python3 test_suite.py` to see the loop, injection, pruning, and reset simulations.

## Integration boundary

Run sanitization before untrusted text is combined with policy-bearing context. Run loop checks immediately before side effects such as tool execution, network calls, or file writes. Keep authorization, least-privilege tool design, output validation, secret isolation, and human approval in the surrounding application.

The repository includes placement examples for raw OpenAI-compatible loops, LangChain adapters, and CrewAI-style tool wrappers. Those frameworks remain optional; the core has no third-party dependencies.

## Limitations and responsible use

The sanitizer is signature-based and can miss novel or obfuscated attacks while producing false positives. MD5 values are repeat-detection fingerprints, not integrity proofs. State is in memory and process-local. Context limits use character counts rather than provider-specific tokenization. Multi-process deployments need an explicit shared-state design.

Use this project in systems you own or are authorized to test. Do not treat a passing check as proof of safety, and add human approval before consequential actions involving private data, money, infrastructure, or people.

## Testing

```bash
python3 -m py_compile agent_hardener.py test_suite.py
python3 -m unittest test_suite.py
```

## License

The core project is released under the MIT License. See `LICENSE`.
