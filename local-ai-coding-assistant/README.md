# Local AI Coding Assistant

Explain code, detect errors and suggest improvements using a local LLM.

**Owner:** Hisham Zakaria
**Stack:** Ollama, CodeLlama, Python, Streamlit

## Features
**AI tasks (need Ollama)**
- Explain Code, Detect Errors, Suggest Improvements
- **Fix Code** and **Add Documentation** with a before/after diff, Python syntax check and download
- **Generate Tests** and **Convert Language**
- **Follow-up chat** about the same code, with conversation download
- Streaming answers in English or Hinglish, session history you can reopen

**Offline tools (no model needed)**
- **Code Metrics:** line counts, approximate complexity and docstring status per Python function
- **Project Scan:** check all Python files in a ZIP and download a report
- Rules include syntax errors, bare `except`, mutable defaults, `eval`/`exec`,
  `shell=True`, possible hardcoded secrets and unused imports

Your code is never executed. No API key is needed; code is sent only to your
local Ollama server by default.

## Requirements
- Python 3.9+
- [Ollama](https://ollama.com/download)
- RAM: about 8 GB is recommended for `codellama:7b`

Internet is needed once to install packages and download the model.

## Setup
1. Install Ollama, then download the model:
   ```bash
   ollama pull codellama:7b
   ```
2. Make sure Ollama is running. If the desktop app is not open, run `ollama serve`.
3. Start the app:
   - **Windows:** double-click `run.bat`
   - **Linux / macOS:** `./run.sh` (or `bash run.sh`)
4. Open http://localhost:8501

The run scripts check packages on every start. For later offline use, activate
`.venv` and run `python -m streamlit run app.py`.

### Manual setup
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Configuration (optional environment variables)
| Variable | Default | Purpose |
|---|---|---|
| `OLLAMA_MODEL` | `codellama:7b` | Preselected model |
| `OLLAMA_HOST_URL` | `http://localhost:11434` | Ollama address. A remote address sends your code to that machine. |
| `OLLAMA_NUM_CTX` | `4096` | Context window size |

## How it works
```
Streamlit UI -> static check (Python) -> prompt builder -> Ollama -> streamed answer
```

## Project structure
```
app.py                  Streamlit interface
core/config.py          Settings
core/ollama_client.py   Ollama API client
core/prompts.py         Prompt templates
core/static_checker.py  Python rule checks
core/code_tools.py      Code extraction, diff, chat trimming
core/metrics.py         Complexity metrics
core/project_scanner.py ZIP project scan
tests/                  Unit tests
examples/               Buggy sample code
```

## Tests
```bash
pip install -r requirements-dev.txt
python -m pytest
```
The tests use a fake Ollama server, so no model is needed.

## Troubleshooting
| Problem | Fix |
|---|---|
| Cannot reach Ollama | Open the Ollama app or run `ollama serve` |
| Model not found | `ollama pull codellama:7b` |
| Slow answers or timeout | Send less code or use a smaller model |
| Weak Hinglish output | Choose English; CodeLlama is mainly suited to English |

## Limitations
- A small local model can miss bugs or report false ones. Verify its advice.
- The static check covers Python only and a few common rules. Unused-import
  detection can be wrong (for example, names used only in string annotations).
- AI input is limited to 8,000 characters. Long code or chats may still exceed
  the context window; older follow-ups are dropped first. A larger
  `OLLAMA_NUM_CTX` helps but uses more memory.
- A passing syntax check does not mean a fix is correct. Review the diff and test it.
- Project Scan reads up to 200 Python files (2 MB unpacked) and does not use AI.
- History is lost when the browser session ends.
