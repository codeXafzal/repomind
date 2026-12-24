"""Intent routing and prompts for repository-backed integration guides."""
import re
from typing import Literal

Task = Literal["auto", "explain", "guide"]

GUIDE = re.compile(
    r"\b(?:reuse|re-use|integrate|incorporate|adapt|port)\b"
    r"|\b(?:my|our|another)\s+(?:own\s+)?(?:project|app|application|website|backend|frontend|codebase)\b"
    r"|\bhow\s+(?:can|could|do|should|would)\s+i\s+(?:use|import|install|implement|add|copy|build)\b"
    r"|\bhow\s+to\s+(?:use|install|import|implement|integrate|add|copy|build)\b"
    r"|\b(?:give|show|write)\s+(?:me\s+)?(?:the\s+)?code\s+to\s+(?:use|implement|integrate|add)\b"
    r"|\b(?:implementation guide|step[- ]by[- ]step|setup steps|installation steps|usage example)\b"
    r"|\b(?:useful features|what can i (?:use|learn|copy)|can i use)\b",
    re.I,
)


def wants_guide(task: Task, question: str) -> bool:
    return task == "guide" or (task == "auto" and bool(GUIDE.search(question)))


GUIDE_INSTRUCTION = """Write a practical integration guide based on the selected repository and retrieved evidence.
Start with **What to use**: identify the specific public API, component or pattern and cite its excerpts.
Then give **Steps**: numbered instructions with the dependency or setup command if supported, file placement and how to connect it. 
Provide **Example**: a small original, clearly labeled adaptation for the user's target language/stack, in fenced code blocks with language labels. Keep commands separate from code. Prefer using public APIs/installing packages when practical. Do not imply an inferred API or package exists without evidence; label proposed code and assumptions. Never invent source files or copy large third-party code blocks verbatim. Check the repository's license before reusing existing code; if license is unknown, say it needs checking. Do not claim that public visibility grants permission. Do not execute anything. If the target stack is absent, state a reasonable assumption or ask a short clarifying question. Finish with a quick way to test and verify the integration. Be concise and specific; omit unsupported details."""
