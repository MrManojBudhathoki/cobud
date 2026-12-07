import os

def write_file(filename: str, content: str):
    with open(filename, "w") as f:
        f.write(content)
    print(f"✓ Wrote {filename}")

def read_file(filename: str) -> str:
    with open(filename, "r") as f:
        return f.read()

def read_project_memory() -> str:
    if os.path.exists("project_memory.md"):
        return read_file("project_memory.md")
    return "No project memory yet — this is a new project."