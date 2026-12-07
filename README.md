# Co-Bud

Co-Bud is a terminal-based Python coding assistant that runs Qwen2.5-Coder locally through Ollama. It classifies requests, proposes task plans, and previews file edits for approval. Saved plans can be resumed in the terminal. Repository-aware planning is in development.

## Run locally

With Python 3 and Ollama installed, start the Ollama service and download the model.

```sh
ollama pull qwen2.5-coder:3b-instruct
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

Review proposed changes before approving them. Run the assistant in a working copy of the project you want it to edit.
