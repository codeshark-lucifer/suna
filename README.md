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
| Agent (default) | Open Notepad | Routes requests to apps, files, desktop or chat |
| Chat | Explain Python queues in three sentences | Streams an answer without tools |
| Files | Create notes.txt containing Buy tea | Reviews the complete proposed file before saving |
| Files | Read notes.txt and summarize it | Reads UTF-8 files inside the workspace |
| Desktop | Open example.org in Edge | Asks for screenshots, then reviews each proposed action |
| Background | Click Save | Uses a separate control selection in one chosen window |

### Background pointer and typing

Select **Background**, choose a target window, and leave it open and restored. You can keep another window in front. Use **Refresh windows** after opening a new app or changing a window title. Refreshing clears the target. Commands work by voice or keyboard without a vision model.

| Command | Effect |
| --- | --- |
| List controls | Show up to 150 supported controls with numbers |
| Point to Save | Remember the named control without moving your mouse |
| Click | Activate the remembered button |
| Click #2 | Activate the second control from the last list or select an edit field |
| Type hello | Append to the selected field, or the only editable field |
| Type "hello" into Search | Append to the field named Search |

The pointer remembers a control, not a pixel coordinate. Suna uses Windows UI Automation and standard Windows control messages. It does not move your cursor, issue global keystrokes, or replace your clipboard in Background mode. The receiving app can still change focus or open dialogs. Avoid editing the same field simultaneously. A control may reject input in a browser, game, minimized window, or elevated app. Use Desktop mode explicitly for physical mouse control.

**Settings → Control mouse, keyboard and browser** governs activation and typing. Listing or pointing does not need a screenshot or an approval prompt. Block disables background inspection too. Control labels and typed commands can appear in saved history. Avoid entering secrets.

Files mode creates `workspace/` on first use. Place documents there or set `$env:SUNA_WORKSPACE = 'D:\MyNotes'` before launching. Use a dedicated folder. The GUI checks workspace permission once per file request. Access through links and junctions is rejected. Listings stop at 200 entries and reads at 32,000 characters. Writes replace the entire file, require an existing parent directory and end the turn. Verify the proposed path and contents. This is an application-level check, not an OS sandbox.

Desktop mode can affect any focused application, including files outside the workspace. Hide sensitive information before allowing screenshots. After each approval, focus the intended window within four seconds. The active window must match the captured window for the action to proceed. The model can misidentify controls and the screen can change. Check coordinates and shortcuts carefully. Typing replaces the clipboard. Move the pointer to a corner to trigger PyAutoGUI's fail-safe at its next operation. Each goal starts fresh and stops after at most 15 steps.

Agent handles typed requests and final speech transcripts the same way. Try “Open Notepad”, “Launch Calculator”, “Open File Explorer” or “Open notes.txt in Notepad” for an existing workspace file. These direct commands also work in Desktop mode without screenshots or Ollama. Opening a document checks both workspace and app permissions. Other Agent requests use rules and a local model to choose one workflow per request. Review the proposed tool before approving. By default, Agent asks before accessing workspace files and separately for writes.

### Local time and screen sharing

Ask “What time is it?” or “What's the date today?” to use the computer's local clock directly, even when Ollama is offline. The top bar shows local date, time and UTC offset.

In Agent or Desktop, click **Share screen** and confirm to start a live primary-display preview. Hide private windows first. Suna captures up to five frames per second, keeps the latest and an earlier changed frame in memory, and sends selected PNG frames to local Ollama on request. The model does not process every video frame. Answers may be saved in conversation history.

- Ask “What's on my screen?” or “What changed on my screen?” for a read-only answer. Comparisons need a recent change within 15 seconds.
- Select **Ask about screen only** to treat all requests as questions while sharing. Click the preview to focus on a smaller area for text recognition. **Full display** clears the focus.
- Automation uses the full screen and checks the area around a planned click again when sharing. Outside sharing, desktop automation uses individual screenshots with its own permission checks.
- **Stop sharing**, **Stop** or Escape cancels the request and releases the stream. Changing modes or opening Settings also stops sharing. Already submitted model calls may finish in the background.

### Settings

Open **Settings** in the top bar. Each GUI tool group has three choices. **Ask every time** is the default. **Always allow** skips review after you confirm the change. **Block** prevents that tool from running. Choose **Reset defaults** and **Save** to restore prompts. Settings persist in `data/settings.json` across restarts and apply to typed and spoken requests. CLI permissions are independent.

Workspace access and writes have separate controls. Desktop automation uses its own screenshot and input controls and can affect files and apps outside the workspace. Blocking a direct file or app tool does not restrict desktop clicks and keystrokes. Keep desktop actions on **Ask every time** to review them.

**Startup & voice** controls the next launch mode, microphone engine, recognition language and spoken replies. Opening Settings stops listening. Start voice again after closing the panel.

### Speech recognition

The launcher attempts to install [TinyASR](https://github.com/dkaraush/tinyasr) when its DLL is missing. Setup needs Git, Rust with Cargo and a compatible linker, plus access to GitHub. It fetches source and the English/Khmer and Silero models, builds a Windows DLL, checks C API version 10 and feeds silence to both language sessions before installing under `models/tinyasr/`. Review upstream licensing before redistribution. To retry manually run `.\.venv\Scripts\python.exe -m suna.install_asr`.

Start voice and wait for Voice ready. The microphone button displays the active engine. TinyASR uses its own voice detection and shows interim words in the status area. Only committed text goes to the agent. Each commit starts a request, so long dictation can span multiple requests. Use headphones to avoid self-interruption. Changing modes stops listening. Spoken replies are off by default. Enable **Speak replies** to hear responses starting with the next turn.

English defaults to TinyASR with local Whisper fallback on load failure. Whisper uses 0.3 seconds of sound to start, 0.8 seconds of silence to finish and splits at 30 seconds. To skip downloads and use Whisper directly set `$env:SUNA_STT = "whisper"`. To require TinyASR set `$env:SUNA_STT = "tinyasr"`.

For Khmer input set `$env:SUNA_LANGUAGE = "km"` before running `.\start.ps1`. Khmer requires TinyASR. Language selection affects recognition only. Windows speech output still uses the installed default voice.

The GUI stores completed questions and answers in plaintext in `data/history.sqlite3`, grouped by mode and file workspace. The last ten turns are displayed and supplied to Chat and Files. Clear history deletes stored rows for the current scope. Screenshots are processed in memory. Answers may include sensitive screen or file content.

## Configuration

Set environment variables in PowerShell before launch. Defaults are defined in `suna/config.py` and `suna/voice.py`.

| Variable | Default |
| --- | --- |
| OLLAMA_MODEL | qwen3:0.6b |
| SUNA_ROUTER_MODEL | Same as OLLAMA_MODEL |
| SUNA_FILE_MODEL | qwen3-vl:2b-instruct |
| SUNA_VISION_MODEL | qwen3-vl:2b-instruct |
| SUNA_PORT | 11434 |
| SUNA_WORKSPACE | workspace folder in this project |
| SUNA_STT | auto |
| SUNA_LANGUAGE | en |
| SUNA_VOICE_THRESHOLD | 0.012 RMS (Whisper only) |

## Development

`suna/ui.py` owns Tk and the event queue. `agent.py` and `tools.py` route requests. `files.py` handles workspace operations. `desktop.py` handles vision and actions. `audio.py` runs Windows speech and manages the `voice.py` subprocess for TinyASR or Whisper. `history.py` owns SQLite storage.

Run `realtime_chat.py` for the GUI, `main.py` for the file CLI, `computer_control.py` for one desktop goal, or `whisper_listener.py` for microphone diagnostics. The CLIs use session-only history.

Run `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` for local tests without live inference or desktop interaction.
