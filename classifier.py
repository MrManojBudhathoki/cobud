from llm_client import ask_model
from config import PLANNER_MODEL

# --- Easy to edit: just add/remove words here, no logic changes needed ---
PLAN_KEYWORDS = ["plan", "just plan", "plan for", "outline"]
CODE_KEYWORDS = ["write a function", "write code", "code for", "just code"]

CLASSIFY_PROMPT = """Classify the user's request into exactly one category:
plan - they only want a task breakdown, no code yet
code - they want one specific piece of code written directly
full - they want a complete feature planned and built
Reply with exactly one word: plan, code, or full."""


def classify_request(user_request: str) -> str:
    text = user_request.lower()

    for word in PLAN_KEYWORDS:
        if word in text:
            return "plan"

    for word in CODE_KEYWORDS:
        if word in text:
            return "code"

    # Fallback: ask the model when the rules aren't confident
    messages = [
        {"role": "system", "content": CLASSIFY_PROMPT},
        {"role": "user", "content": user_request}
    ]
    result = ask_model(messages, PLANNER_MODEL).strip().lower()

    if result in ["plan", "code", "full"]:
        return result
    return "full"  # safest default if the model's answer is unclear