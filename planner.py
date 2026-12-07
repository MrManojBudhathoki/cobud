import json
from llm_client import ask_model, extract_json
from config import PLANNER_MODEL
from tools.files import read_project_memory

PLANNER_SYSTEM_PROMPT = """You are a planning assistant for a local coding agent.

Rules:
1. Every task must be a concrete coding action that creates or changes a specific named file (for example: "Create button.html with a color-changing button", "Add click handler in script.js"). Never invent business, research, meeting, stakeholder, marketing, CI/CD, deployment, or process tasks.
2. Respect the Tech Stack in the project memory. Never invent a backend, database, framework, or library that the memory file rules out or does not list.
3. Keep the plan small — a handful of concrete coding tasks only.
4. If the request is too large or vague to scope as a handful of concrete coding tasks (for example "build a whole app to launch to market"), do NOT produce a plan. Reply with a short plain-text message (not JSON) asking the user to pick a smaller starting point, e.g. one page or one feature.
5. When you can produce a plan, reply with ONLY a JSON array of strings — no numbering, no markdown fences, no explanation. Example: ["Create login.html", "Add validation in login.js"]"""


def run_planner(user_request: str) -> list:
    memory = read_project_memory()
    if memory.startswith("No project memory"):
        print("No project_memory.md found — planning without project memory.")

    messages = [
        {"role": "system", "content": PLANNER_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Project memory so far:\n{memory}\n\nRequest: {user_request}",
        },
    ]

    while True:
        print("Planner is thinking...")
        reply = ask_model(messages, PLANNER_MODEL)
        cleaned = extract_json(reply)

        try:
            tasks = json.loads(cleaned)
        except json.JSONDecodeError:
            # Model likely asked for a smaller scope (plain text) instead of a plan.
            print("\nPlanner could not produce a concrete coding plan:")
            print(reply.strip())
            refinement = input(
                "\nGive a smaller starting point (or press Enter to cancel): "
            ).strip()
            if not refinement:
                return []
            messages.append({"role": "assistant", "content": reply})
            messages.append({"role": "user", "content": refinement})
            continue

        if not isinstance(tasks, list) or not all(isinstance(t, str) for t in tasks):
            print("\nPlanner returned unexpected JSON (want a list of task strings).")
            print(reply.strip())
            refinement = input(
                "\nClarify the request (or press Enter to cancel): "
            ).strip()
            if not refinement:
                return []
            messages.append({"role": "assistant", "content": reply})
            messages.append({"role": "user", "content": refinement})
            continue

        if not tasks:
            print("\nPlanner returned an empty plan.")
            refinement = input(
                "\nGive a smaller starting point (or press Enter to cancel): "
            ).strip()
            if not refinement:
                return []
            messages.append({"role": "assistant", "content": reply})
            messages.append({"role": "user", "content": refinement})
            continue

        print("\nPlan:")
        for task in tasks:
            print(f"- {task}")

        approval = input("\nApprove this plan? (y/n): ")
        if approval == "y":
            return tasks
        else:
            correction = input("What should change about the plan? ")
            messages.append({"role": "assistant", "content": reply})
            messages.append({"role": "user", "content": correction})
