# AgentHardener

**AgentHardener** is a framework-agnostic, zero-dependency Python utility suite for hardening autonomous AI agents at runtime. It provides three small, composable defenses: repetitive tool-call detection, known prompt-injection signature blocking, and bounded conversational-context pruning.

The core module uses only Python 3 standard-library modules: `time`, `hashlib`, `typing`, `logging`, and `re`. Copy `agent_hardener.py` into an existing project, import it as a module, or vendor it into a larger open-core system.

## Why it exists

Autonomous agents tend to fail in a few expensive and operationally frustrating ways. A tool loop can repeatedly call the same action and consume API budget. An untrusted input can contain an instruction that attempts to override the application’s policy or expose hidden context. A long-running conversation can grow until the model rejects the request or loses the information that matters.

AgentHardener is deliberately small. It does not try to replace model-level safety, access control, policy enforcement, evaluation, or human review. Instead, it supplies deterministic runtime guardrails that can sit around an agent loop regardless of which model provider or orchestration framework is underneath.

## Features

| Component | Purpose | Primary API |
|---|---|---|
| `LoopInterceptor` | Tracks sliding-window MD5 fingerprints of payloads or tool calls per session and raises when one repeats too often. | `check_loop(session_id, payload)` |
| `InjectionSanitizer` | Scans text with pre-compiled, case-insensitive regular expressions for common override and prompt-injection signatures. | `sanitize(text)` |
| `ContextPruner` | Keeps a system message and recent history while dropping old messages that exceed character or message limits. | `prune(messages)` |
| `AgentHardener` | Exposes one wrapper around all three defenses. | `check_loop`, `sanitize_input`, `prune_context` |

## Quick start

```python
from agent_hardener import (
    AgentHardener,
    AgentLoopException,
    PromptInjectionException,
)

hardener = AgentHardener(
    max_repetitions=3,
    loop_time_window=60.0,
    max_context_chars=12_000,
    max_context_messages=40,
    reserve_recent_messages=5,
)

session_id = "session-42"

try:
    clean_input = hardener.sanitize_input(user_text)
    hardener.check_loop(session_id, {"tool": "search", "query": query})
    safe_messages = hardener.prune_context(messages)
except PromptInjectionException:
    reject_request("Input matched a known injection signature")
except AgentLoopException:
    stop_agent("Repeated tool payload detected")
```

## Minimal framework integrations

The examples below show placement. AgentHardener remains dependency-free; the surrounding framework remains an optional dependency owned by your application.

### Raw OpenAI-compatible chat loop

```python
from agent_hardener import AgentHardener, AgentLoopException, PromptInjectionException

hardener = AgentHardener()
session_id = "raw-session"
messages = [{"role": "system", "content": "You are a careful assistant."}]

user_text = hardener.sanitize_input(user_text)
messages.append({"role": "user", "content": user_text})
messages = hardener.prune_context(messages)

# Before executing any model-requested tool call:
try:
    hardener.check_loop(session_id, tool_call_payload)
except AgentLoopException:
    raise RuntimeError("Agent halted: repeated tool call")

# client.chat.completions.create(model=..., messages=messages, tools=...)
```

### LangChain

Place sanitization at the boundary and loop checking immediately before tool execution. The exact callback or executor API can vary by LangChain version, so keep AgentHardener in your own adapter layer.

```python
from agent_hardener import AgentHardener, AgentLoopException

hardener = AgentHardener()
session_id = "langchain-session"

safe_text = hardener.sanitize_input(user_text)

# In your tool wrapper:
def guarded_tool_call(tool_name, tool_input):
    payload = {"tool": tool_name, "input": tool_input}
    hardener.check_loop(session_id, payload)
    return actual_tool.invoke(tool_input)

# Before invoking the chain:
messages = hardener.prune_context(messages)
# chain.invoke({"input": safe_text, "chat_history": messages})
```

### CrewAI

Wrap each tool implementation or task-execution adapter. The guard should run before side effects, not after the tool has already made a network request.

```python
from agent_hardener import AgentHardener, AgentLoopException

hardener = AgentHardener()
session_id = "crew-session"

def guarded_crew_tool(**kwargs):
    hardener.check_loop(session_id, {"tool": "crew_tool", "arguments": kwargs})
    return real_crew_tool(**kwargs)

# Pass guarded_crew_tool to the CrewAI agent as the tool implementation.
# Sanitize user-provided task text before constructing the task.
# task = Task(description=hardener.sanitize_input(description), ...)
```

## API notes

`LoopInterceptor` stores an in-memory history per session. Its MD5 value is a repeat-detection fingerprint only; it is **not** a cryptographic integrity proof. Call `reset_session(session_id)` when a run completes or a session expires. In a multi-process deployment, place session state behind a shared store or use a process-local interceptor intentionally.

`InjectionSanitizer` is a deterministic signature filter, not a complete prompt-injection solution. It will not detect every possible attack and may produce false positives. Use it together with least-privilege tools, explicit authorization, output validation, secret isolation, and human approval for consequential actions. Set `raise_on_detection=False` only when your application has a clear policy for neutralizing and reviewing matched text.

`ContextPruner` uses character counts rather than model-specific tokenization. It preserves an initial `system` message and the most recent `reserve_recent_messages` entries, then admits older messages while limits allow. For strict provider token budgets, pair it with the provider’s tokenizer or set conservative character limits.

## Running the tests

The repository intentionally has no third-party test dependency.

```bash
python3 -m py_compile agent_hardener.py test_suite.py
python3 -m unittest test_suite.py
```

The test suite covers a repeated tool-call loop, known injection signatures, non-raising sanitization, safe context pruning, system-message preservation, and session reset behavior.

## Project status and scope

AgentHardener is an open-core starting point for deterministic guardrails around agent runtimes. The current core is intentionally small and synchronous. Future extensions may include structured event hooks, configurable policy objects, persistent state adapters, richer context strategies, and benchmark fixtures, but those should remain optional so the dependency-free core stays easy to audit.

## License

The core project is released under the MIT License. See `LICENSE`.

## Responsible use

Use AgentHardener to protect systems you own or are authorized to test. It is a guardrail layer, not a guarantee of safety or security. Review any deployment that can send messages, access private data, move money, change infrastructure, or affect people without a human approval path.
