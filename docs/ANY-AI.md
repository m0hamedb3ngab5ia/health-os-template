# Use it with any AI

Your data is the same plain files whichever you pick, so you can switch any day.

| You have | Do this | Status |
|---|---|---|
| **Claude Code** | `claude` in this folder, then "set me up" | tested, full setup |
| **Codex** | `codex` in this folder, then "set me up" | tested: setup |
| **Gemini CLI, Cursor, Copilot, other coding agents** | open this folder, then "set me up" | should work through `AGENTS.md`; not tested by us |
| **A local model** (private, no subscription) | `bin/chat.py`, below | program tested; no particular model tested yet |
| **An API key** (OpenAI, OpenRouter, any compatible service) | `bin/chat.py`, below | same program |
| **Only a chat app or a phone** | paste the prompt from [CHATBOT.md](CHATBOT.md) | tested with Claude without any tools |

An agent that doesn't pick up the setup by itself: tell it "read AGENTS.md, then set me up".
Codex and other sandboxed agents may ask before they write to `data/`. That is expected.

## Any model: `bin/chat.py`
A small chat program that needs only Python. It gives the model three tools: run the Health OS scripts, read files of this project (never those of a part that is off),
and save your medical notes. It can't run other commands. It asks you first, in the terminal, before it imports a file, changes the reminder schedule or
sets where notifications go.

**Local, with [Ollama](https://ollama.com):**
```sh
ollama pull <model>          # pick one that Ollama lists under "tools"
OLLAMA_CONTEXT_LENGTH=32768 ollama serve
bin/chat.py --model <model>
```
The rules and skills are long, so a short context makes the model forget them. Small models make mistakes: check what they log.
Ollama also lists cloud models; those do not run on your computer. LM Studio, llama.cpp and vLLM work the same way with `--url`, for example `--url http://localhost:1234/v1`.

**A service:**
```sh
export HEALTH_OS_API_KEY=...        # never put a key in a file of this project
bin/chat.py --url https://openrouter.ai/api/v1 --model <model>
```
What you type, and the health data the model reads, goes to that service. The program says where at the start.

## What changes between them
Without web access (`bin/chat.py`) food numbers come from the model's memory, so they are rougher. Photos need an agent or chatbot that can see images.
