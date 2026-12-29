# Suna

Windows assistant for local Ollama models, typed requests and English or Khmer voice input.

## Launch

From PowerShell in this directory, run `.\start.ps1`. The launcher uses the project's virtual environment. It reuses Ollama or starts a local server and stops that server when Suna exits. If scripts are disabled, run `ollama serve` in a separate terminal and `.\.venv\Scripts\python.exe -m suna` here.

## First-time setup

Install Python with Tk, PowerShell, and Ollama. The dependency versions below were tested with Python 3.14 on Windows. Start Ollama before pulling models.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ollama pull qwen3:0.6b
ollama pull qwen3-vl:2b-instruct
.\.venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; snapshot_download('Systran/faster-whisper-tiny.en', local_dir='models/whisper-tiny.en')"
.\start.ps1
```

Whisper is optional for typed requests. The application sends requests to loopback Ollama. Use local models for offline use. Desktop actions such as opening a website can access the internet.

## Workflow

Choose a mode before typing or starting voice. Enter submits. A new request or detected speech interrupts the current response. Stop or Escape cancels pending work. A blocked model call can continue in the background until it returns. Completed actions cannot be undone by Stop.

| Mode | Example | Behavior |
| --- | --- | --- |
| Chat | Explain Python queues in three sentences | Streams an answer without tools |
| Files | Create notes.txt containing Buy tea | Reviews the complete proposed file before saving |
| Files | Read notes.txt and summarize it | Reads UTF-8 files inside the workspace |
| Desktop | Open example.org in Edge | Asks for screenshots, then reviews each proposed action |

Files mode creates `workspace/` on first use. Place documents there or set `$env:SUNA_WORKSPACE = 'D:\MyNotes'` before launching. Use a dedicated folder. Reads and listings within that folder require no prompt. Access through links and junctions is rejected. Listings stop at 200 entries and reads at 32,000 characters. Writes replace the entire file, require an existing parent directory and end the turn. Verify the proposed path and contents. This is an application-level check, not an OS sandbox.

Desktop mode can affect any focused application, including files outside the workspace. Hide sensitive information before allowing screenshots. After each approval, focus the intended window within four seconds. The active window must match the captured window for the action to proceed. The model can misidentify controls and the screen can change. Check coordinates and shortcuts carefully. Typing replaces the clipboard. Move the pointer to a corner to trigger PyAutoGUI's fail-safe at its next operation. Each goal starts fresh and stops after at most 15 steps.

### Speech recognition

The launcher attempts to install [TinyASR](https://github.com/dkaraush/tinyasr) when its DLL is missing. Setup needs Git, Rust with Cargo and a compatible linker, plus access to GitHub. It fetches source and the English/Khmer and Silero models, builds a Windows DLL, checks C API version 10 and feeds silence to both language sessions before installing under `models/tinyasr/`. Review upstream licensing before redistribution. To retry manually run `.\.venv\Scripts\python.exe -m suna.install_asr`.

Start voice and wait for Voice ready. The microphone button displays the active engine. TinyASR uses its own voice detection and shows interim words in the status area. Only committed text goes to the agent. Each commit starts a request, so long dictation can span multiple requests. Use headphones to avoid self-interruption. Changing modes stops listening. Speak replies applies to the next turn.

English defaults to TinyASR with local Whisper fallback on load failure. Whisper uses 0.3 seconds of sound to start, 0.8 seconds of silence to finish and splits at 30 seconds. To skip downloads and use Whisper directly set `$env:SUNA_STT = "whisper"`. To require TinyASR set `$env:SUNA_STT = "tinyasr"`.

For Khmer input set `$env:SUNA_LANGUAGE = "km"` before running `.\start.ps1`. Khmer requires TinyASR. Language selection affects recognition only. Windows speech output still uses the installed default voice.

The GUI stores completed questions and answers in plaintext in `data/history.sqlite3`, grouped by mode and file workspace. The last ten turns are displayed and supplied to Chat and Files. Clear history deletes stored rows for the current scope. Screenshots are processed in memory. Answers may include sensitive screen or file content.

## Configuration

Set environment variables in PowerShell before launch. Defaults are defined in `suna/config.py` and `suna/voice.py`.

| Variable | Default |
| --- | --- |
| OLLAMA_MODEL | qwen3:0.6b |
| SUNA_FILE_MODEL | qwen3-vl:2b-instruct |
| SUNA_VISION_MODEL | qwen3-vl:2b-instruct |
| SUNA_PORT | 11434 |
| SUNA_WORKSPACE | workspace folder in this project |
| SUNA_STT | auto |
| SUNA_LANGUAGE | en |
| SUNA_VOICE_THRESHOLD | 0.012 RMS (Whisper only) |

## Development

`suna/ui.py` owns Tk and the event queue. `agent.py` routes requests and streams replies. `files.py` handles workspace operations. `desktop.py` handles vision and actions. `audio.py` runs Windows speech and manages the `voice.py` Whisper subprocess. `history.py` owns SQLite storage.

The original entry points remain available. Run `realtime_chat.py` for the GUI, `main.py` for the file CLI, `computer_control.py` for one desktop goal, or `whisper_listener.py` for microphone diagnostics. The CLIs use session-only history. The older `speech_listener.ps1` is independent.

Run `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` for local tests without live inference or desktop interaction.
