import os
import difflib
import json
from llm_client import ask_model, extract_json
from config import CODER_MODEL
from tools.files import write_file, read_file

CODER_SYSTEM_PROMPT = """You are a coding assistant. You will be given ONE specific task, and a list of files that already exist in this project.
If the task belongs in an existing file, reuse that exact filename rather than creating a new one — you will be shown that file's current content so you can update it.
For .html files, write a complete document that starts with <!DOCTYPE html> (no text before it). Link related .css/.js files with <link> and <script> tags when needed.
Reply with a JSON object with exactly two fields: "filename" and "content" (the COMPLETE new content for that file, including anything from before that should stay).
Reply with ONLY the JSON object, nothing else — no explanation, no markdown code blocks, no extra text.
Example: {"filename": "add.py", "content": "def add(a, b):\\n    return a + b"}"""

SUMMARY_SYSTEM_PROMPT = """Write one short, factual line describing what was just built, for a project memory file. Focus on the filename and any key conventions used (colors, naming, structure). No more than one sentence. Reply with plain text only — no quotes, no markdown, no file dumps."""


def summarize_task(task: str, filename: str, content: str) -> str:
    messages = [
        {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
        {"role": "user", "content": f"Task: {task}\nFile: {filename}\nContent:\n{content[:1500]}"},
    ]
    summary = ask_model(messages, CODER_MODEL).strip()
    # Keep memory entries to a single clean line
    summary = " ".join(summary.splitlines()).strip().strip('"').strip("'")
    return summary


def append_to_section(section_header: str, line: str):
    """Insert `line` directly under `## {section_header}` in project_memory.md."""
    path = "project_memory.md"
    marker = f"## {section_header}"

    if not os.path.exists(path):
        print(f"Warning: {path} not found — creating it with heading '{marker}'.")
        with open(path, "w") as f:
            f.write(f"{marker}\n{line}\n")
        return

    with open(path, "r") as f:
        content = f.read()

    if marker not in content:
        print(
            f"Warning: heading '{marker}' not found in {path} — "
            f"creating it at the end of the file."
        )
        if content and not content.endswith("\n"):
            content += "\n"
        content += f"\n{marker}\n{line}\n"
    else:
        # Insert the new line immediately after the heading line, preserving the rest.
        lines = content.splitlines(keepends=True)
        new_lines = []
        inserted = False
        for existing in lines:
            new_lines.append(existing)
            if not inserted and existing.rstrip("\r\n") == marker:
                entry = line if line.endswith("\n") else line + "\n"
                new_lines.append(entry)
                inserted = True
        if inserted:
            content = "".join(new_lines)
        else:
            # Heading matched as substring but not as a full line — fall back.
            content = content.replace(marker, f"{marker}\n{line}", 1)

    with open(path, "w") as f:
        f.write(content)


def _is_broken_output(filename: str, content: str, previous: str | None) -> str | None:
    """Return a reason string if the model output looks clearly broken, else None."""
    stripped = content.lstrip()
    lower_name = filename.lower()

    if lower_name.endswith((".html", ".htm")):
        doctype_pos = stripped.lower().find("<!doctype html>")
        if doctype_pos > 0:
            return (
                "HTML content appears before <!DOCTYPE html> "
                "(garbage/preamble at the start of the file)."
            )
        html_pos = stripped.lower().find("<html")
        if html_pos > 0 and doctype_pos == -1:
            return "Non-HTML text appears before the <html> tag."

    if previous is not None and len(previous) > 0:
        if len(content) < len(previous) / 2:
            return (
                "Edited file is shorter than half the original with no clear reason "
                f"(new {len(content)} chars vs old {len(previous)} chars)."
            )
    return None


def _parse_coder_json(reply: str):
    """Parse coder reply into (result_dict, cleaned_json_text). Raises JSONDecodeError."""
    cleaned = extract_json(reply)
    result = json.loads(cleaned)
    return result, cleaned


def _ask_json_retry(coder_messages: list, reply: str, detail: str):
    coder_messages.append({"role": "assistant", "content": reply})
    coder_messages.append({
        "role": "user",
        "content": (
            f"{detail} Reply with ONLY a JSON object like "
            '{"filename": "file.ext", "content": "..."} — '
            "no markdown fences, no explanation."
        ),
    })


def run_coder_on_task(task: str, existing_files: list):
    file_context = (
        f"Files already created so far: {existing_files}"
        if existing_files
        else "No files created yet."
    )

    coder_messages = [
        {"role": "system", "content": CODER_SYSTEM_PROMPT},
        {"role": "user", "content": f"{file_context}\n\nTask: {task}"},
    ]
    shown_existing_content = set()

    while True:
        print("Coder is working on this...")
        reply = ask_model(coder_messages, CODER_MODEL)

        try:
            result, cleaned = _parse_coder_json(reply)
        except (json.JSONDecodeError, ValueError, TypeError) as e:
            print(f"Could not parse coder JSON ({e}). Asking model to retry...")
            _ask_json_retry(
                coder_messages,
                reply,
                "Your previous reply was not valid JSON.",
            )
            continue

        if (
            not isinstance(result, dict)
            or "filename" not in result
            or "content" not in result
        ):
            print("Coder JSON missing filename/content. Asking model to retry...")
            _ask_json_retry(
                coder_messages,
                reply,
                'Your JSON must include keys "filename" and "content".',
            )
            continue

        filename = result["filename"]
        content = result["content"]
        if not isinstance(content, str):
            content = str(content)
            result["content"] = content

        # Once per filename: if it already exists, feed current content and rewrite.
        if filename not in shown_existing_content and os.path.exists(filename):
            shown_existing_content.add(filename)
            current_content = read_file(filename)
            coder_messages.append({"role": "assistant", "content": cleaned})
            coder_messages.append({
                "role": "user",
                "content": (
                    f"That file already exists with this content:\n{current_content}\n\n"
                    "Rewrite it completely, incorporating the new task. "
                    "Reply with ONLY the JSON object."
                ),
            })
            continue

        previous = read_file(filename) if os.path.exists(filename) else None
        broken_reason = _is_broken_output(filename, content, previous)
        if broken_reason:
            print(f"Rejecting broken output: {broken_reason}")
            coder_messages.append({"role": "assistant", "content": cleaned})
            coder_messages.append({
                "role": "user",
                "content": (
                    f"Your previous output was rejected: {broken_reason} "
                    "Fix it and reply with ONLY the corrected JSON object "
                    '(keys "filename" and "content"). Keep the full file intact.'
                ),
            })
            continue

        print(f"\nFile: {filename}")
        if previous is not None:
            diff = difflib.unified_diff(
                previous.splitlines(keepends=True),
                content.splitlines(keepends=True),
                fromfile=f"a/{filename}",
                tofile=f"b/{filename}",
            )
            diff_text = "".join(diff)
            if diff_text:
                print("--- Diff ---")
                print(diff_text)
            else:
                print("(no changes from current file)")
        else:
            print(content)

        approval = input("\nApprove this? (y/n): ")
        if approval == "y":
            write_file(filename, content)
            summary = summarize_task(task, filename, content)
            append_to_section("File Structure", f"- {summary}")
            if filename not in existing_files:
                existing_files.append(filename)
            return
        else:
            correction = input("What should change? ")
            coder_messages.append({"role": "assistant", "content": cleaned})
            coder_messages.append({"role": "user", "content": correction})


def run_coder(tasks: list):
    existing_files = []
    for task in tasks:
        print(f"\n--- Working on: {task} ---")
        run_coder_on_task(task, existing_files)
