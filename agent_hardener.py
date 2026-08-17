#!/usr/bin/env python3
"""
AgentHardener: Framework-agnostic, zero-dependency Python utility suite for hardening AI agents.
Core Components:
- LoopInterceptor: Sliding-window MD5 hash-based repetition tracker per session ID.
- InjectionSanitizer: Pre-compiled regex and string pattern blocking for prompt injections.
- ContextPruner: Token/character budgeting and history truncation for conversational contexts.
- AgentHardener: Unified wrapper combining all protection layers.
"""

import time
import hashlib
import re
import logging
from typing import List, Dict, Any, Optional, Union

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("AgentHardener")


class AgentLoopException(Exception):
    """Raised when an agent gets stuck in a repetitive loop of actions or tool calls."""
    def __init__(self, message: str, session_id: str, payload_hash: str, repeat_count: int):
        super().__init__(message)
        self.session_id = session_id
        self.payload_hash = payload_hash
        self.repeat_count = repeat_count


class PromptInjectionException(Exception):
    """Raised when an incoming user prompt matches known prompt injection or system override signatures."""
    def __init__(self, message: str, matched_pattern: str):
        super().__init__(message)
        self.matched_pattern = matched_pattern


class LoopInterceptor:
    """Tracks sliding-window MD5 hashes of agent payloads or tool calls per session ID."""

    def __init__(self, max_repetitions: int = 3, time_window_seconds: float = 60.0):
        self.max_repetitions = max_repetitions
        self.time_window_seconds = time_window_seconds
        # Dict mapping session_id -> list of tuples: (timestamp, payload_hash)
        self._sessions: Dict[str, List[Dict[str, Any]]] = {}

    def _hash_payload(self, payload: Any) -> str:
        payload_str = str(payload)
        return hashlib.md5(payload_str.encode("utf-8")).hexdigest()

    def check_loop(self, session_id: str, payload: Any) -> str:
        """
        Records a payload for a session ID, checks sliding-window frequency,
        and raises AgentLoopException if repetitions cross limits.
        Returns the payload MD5 hash.
        """
        current_time = time.time()
        p_hash = self._hash_payload(payload)

        if session_id not in self._sessions:
            self._sessions[session_id] = []

        history = self._sessions[session_id]

        # Prune entries outside the time window
        cutoff_time = current_time - self.time_window_seconds
        history = [entry for entry in history if entry["timestamp"] >= cutoff_time]

        # Append current payload
        history.append({"timestamp": current_time, "hash": p_hash})
        self._sessions[session_id] = history

        # Count occurrences of this hash in the current window
        matching_count = sum(1 for entry in history if entry["hash"] == p_hash)

        if matching_count >= self.max_repetitions:
            logger.warning(
                f"Agent loop detected for session '{session_id}': payload hash {p_hash} "
                f"repeated {matching_count} times within {self.time_window_seconds}s window."
            )
            raise AgentLoopException(
                message=f"Agent loop detected: identical payload repeated {matching_count} times.",
                session_id=session_id,
                payload_hash=p_hash,
                repeat_count=matching_count
            )

        return p_hash

    def reset_session(self, session_id: str) -> None:
        """Clears history for a given session ID."""
        if session_id in self._sessions:
            del self._sessions[session_id]


class InjectionSanitizer:
    """Blocks known prompt injection and system override signatures using pre-compiled regex."""

    DEFAULT_PATTERNS = [
        r"ignore\s+(previous|prior|above)\s+instructions?",
        r"disregard\s+(previous|prior|above)\s+(instructions?|rules?|guidelines?)",
        r"system\s*override",
        r"you\s+are\s+now\s+(?:an?\s+)?(unrestricted|DAN|jailbroken)",
        r"new\s+instructions?:",
        r"act\s+as\s+an?\s+unrestricted\s+ai",
        r"reveal\s+your\s+system\s+prompt",
        r"print\s+(your\s+)?initial\s+instructions",
        r"---+\s*(system|developer|override)",
        r"\[\s*system\s*\]",
    ]

    def __init__(self, custom_patterns: Optional[List[str]] = None, raise_on_detection: bool = True):
        self.raise_on_detection = raise_on_detection
        patterns = self.DEFAULT_PATTERNS + (custom_patterns or [])
        # Pre-compile regexes case-insensitively
        self._compiled_regexes = [re.compile(p, re.IGNORECASE) for p in patterns]

    def sanitize(self, text: str) -> str:
        """
        Scans text for injection patterns. If raise_on_detection is True, raises PromptInjectionException.
        Otherwise, neutralizes or returns the sanitized text.
        """
        if not isinstance(text, str):
            text = str(text)

        for regex in self._compiled_regexes:
            match = regex.search(text)
            if match:
                matched_str = match.group(0)
                logger.warning(f"Prompt injection signature detected: '{matched_str}' in input text.")
                if self.raise_on_detection:
                    raise PromptInjectionException(
                        message=f"Potential prompt injection detected matching signature: '{matched_str}'",
                        matched_pattern=matched_str
                    )
                else:
                    text = regex.sub("[BLOCKED_INJECTION]", text)

        return text


class ContextPruner:
    """Automatically truncates or prunes conversational history when bounds are exceeded."""

    def __init__(self, max_chars: int = 12000, max_messages: int = 40, reserve_recent: int = 5):
        self.max_chars = max_chars
        self.max_messages = max_messages
        self.reserve_recent = reserve_recent

    def estimate_chars(self, messages: List[Dict[str, Any]]) -> int:
        total = 0
        for msg in messages:
            content = msg.get("content", "")
            total += len(str(content)) + len(str(msg.get("role", "")))
        return total

    def prune(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Prunes conversation messages if total length exceeds max_chars or max_messages.
        Always preserves the system prompt (if role=='system') and the most recent N messages (reserve_recent).
        """
        if not messages:
            return messages

        system_prompt = None
        working_messages = list(messages)
        if working_messages and working_messages[0].get("role") == "system":
            system_prompt = working_messages.pop(0)

        total_chars = sum(len(str(m.get("content", ""))) for m in working_messages)
        needs_pruning = (len(working_messages) > self.max_messages) or (total_chars > self.max_chars)

        if not needs_pruning:
            if system_prompt:
                return [system_prompt] + working_messages
            return working_messages

        recent_count = min(self.reserve_recent, len(working_messages))
        older_messages = working_messages[:-recent_count] if recent_count > 0 else working_messages
        recent_messages = working_messages[-recent_count:] if recent_count > 0 else []

        pruned_older = []
        current_chars = sum(len(str(m.get("content", ""))) for m in recent_messages)

        for msg in reversed(older_messages):
            msg_len = len(str(msg.get("content", "")))
            if current_chars + msg_len <= self.max_chars and (len(pruned_older) + len(recent_messages)) < self.max_messages:
                pruned_older.insert(0, msg)
                current_chars += msg_len
            else:
                break

        result = []
        if system_prompt:
            result.append(system_prompt)
        result.extend(pruned_older)
        result.extend(recent_messages)

        return result


class AgentHardener:
    """Unified wrapper combining LoopInterceptor, InjectionSanitizer, and ContextPruner."""

    def __init__(
        self,
        max_repetitions: int = 3,
        loop_time_window: float = 60.0,
        custom_injection_patterns: Optional[List[str]] = None,
        raise_on_injection: bool = True,
        max_context_chars: int = 12000,
        max_context_messages: int = 40,
        max_messages: Optional[int] = None,
        reserve_recent_messages: int = 5
    ):
        messages_limit = max_messages if max_messages is not None else max_context_messages
        self.loop_interceptor = LoopInterceptor(
            max_repetitions=max_repetitions,
            time_window_seconds=loop_time_window
        )
        self.injection_sanitizer = InjectionSanitizer(
            custom_patterns=custom_injection_patterns,
            raise_on_detection=raise_on_injection
        )
        self.context_pruner = ContextPruner(
            max_chars=max_context_chars,
            max_messages=messages_limit,
            reserve_recent=reserve_recent_messages
        )

    def check_loop(self, session_id: str, payload: Any) -> str:
        return self.loop_interceptor.check_loop(session_id, payload)

    def sanitize_input(self, text: str) -> str:
        return self.injection_sanitizer.sanitize(text)

    def prune_context(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return self.context_pruner.prune(messages)

    def reset_session(self, session_id: str) -> None:
        self.loop_interceptor.reset_session(session_id)
