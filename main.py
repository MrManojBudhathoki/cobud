import os
import json
from classifier import classify_request
from planner import run_planner
from coder import run_coder, run_coder_on_task

if os.path.exists("plan.json"):
    resume = input("Found a saved plan. Resume it? (y/n): ")
    if resume == "y":
        with open("plan.json", "r") as f:
            tasks = json.load(f)
        run_coder(tasks)
        exit()

user_request = input("What do you want Co-bud to build? ")
mode = classify_request(user_request)

if mode == "plan":
    tasks = run_planner(user_request)
    if not tasks:
        print("No plan saved.")
    else:
        with open("plan.json", "w") as f:
            json.dump(tasks, f)
        print("\nPlan saved to plan.json. Run Co-Bud again later to build it.")

elif mode == "code":
    run_coder_on_task(user_request, [])

else:  # full
    tasks = run_planner(user_request)
    if tasks:
        run_coder(tasks)
    else:
        print("Nothing to build — planner returned no tasks.")
