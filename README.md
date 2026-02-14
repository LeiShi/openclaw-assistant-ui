# OpenClaw Assistant UI

A voice-and-video desktop assistant interface for [OpenClaw](https://github.com/openclaw). Designed to run on a Raspberry Pi 4, it provides wake word activation, speech-to-text, an animated agent face with expressions, an artifact display panel, and text-to-speech playback -- all communicating with an OpenClaw Gateway over your local network.

## Architecture

```
Raspberry Pi 4 (this app)                   Orange Pi (or any host)
┌─────────────────────────────┐             ┌──────────────────────┐
│  PyQt6 Desktop App          │             │  Docker              │
│  ┌───────────────────────┐  │             │  ┌────────────────┐  │
│  │ Voice Pipeline Thread  │  │  HTTP/SSE  │  │  OpenClaw      │  │
│  │ mic → wake → STT ──────┼──┼────────────┼──│  Gateway       │  │
│  │          TTS ← ────────┼──┼────────────┼──│  :18789        │  │
│  └───────────────────────┘  │             │  │                │  │
│  ┌───────────────────────┐  │             │  │  + pi-ui Skill │  │
│  │ UI (3 panels)          │  │             │  └────────────────┘  │
│  │ • Transcription        │  │             └──────────────────────┘
│  │ • Agent Face           │  │
│  │ • Artifact Viewer      │  │
│  └───────────────────────┘  │
└─────────────────────────────┘
```

The UI sends transcribed speech to the OpenClaw Gateway's OpenAI-compatible `/v1/chat/completions` endpoint via SSE streaming. The agent responds with text (read aloud via TTS) and embedded `ui` directive blocks that control the face expression and artifact panel. Directive blocks are parsed out of the stream and never shown to the user.

## Requirements

- **Python 3.11+**
- **Raspberry Pi 4** (4 GB+ RAM recommended) or any Linux/macOS desktop
- **OpenClaw Gateway** running on the network with HTTP chat completions enabled
- A USB or built-in microphone and speakers/headphone output
- System packages for audio:
  ```
  # Debian/Ubuntu/Raspberry Pi OS
  sudo apt install portaudio19-dev python3-pyaudio libespeak-ng1
  ```

## Installation

### 1. Clone and install

```bash
git clone <repo-url> openclaw_assistant_ui
cd openclaw_assistant_ui
pip install -e .
```

For cloud STT/TTS providers (Deepgram, ElevenLabs):

```bash
pip install -e ".[cloud]"
```

For development/testing:

```bash
pip install -e ".[dev]"
```

### 2. System dependencies (Raspberry Pi OS / Debian)

```bash
# Audio I/O
sudo apt install portaudio19-dev

# Qt6 runtime (if not pulled by pip)
sudo apt install qt6-base-dev libqt6webenginewidgets6

# Piper TTS (local neural TTS)
pip install piper-tts
```

### 3. Create your configuration

```bash
mkdir -p ~/.openclaw-ui
cp config.example.yaml ~/.openclaw-ui/config.yaml
```

Edit `~/.openclaw-ui/config.yaml` to match your setup. See [Configuration](#configuration) below.

### 4. Deploy the pi-ui skill to your OpenClaw instance

Copy the skill definition to your OpenClaw workspace on the machine running the gateway:

```bash
# On the Orange Pi / gateway host:
mkdir -p ~/.openclaw/workspace/skills/pi-ui
scp skill/SKILL.md <gateway-host>:~/.openclaw/workspace/skills/pi-ui/SKILL.md
```

This skill teaches the agent how to embed face expressions and artifact directives in its responses when it detects the `[pi-ui]` tag in the system prompt.

### 5. Enable HTTP chat completions on the gateway

In `~/.openclaw/openclaw.json` on the gateway host, ensure:

```json
{
  "gateway": {
    "http": {
      "endpoints": {
        "chatCompletions": {
          "enabled": true
        }
      }
    }
  }
}
```

Restart the OpenClaw gateway after changing this setting.

## Usage

### Launch the UI

```bash
openclaw-ui
```

Or run directly:

```bash
python -m openclaw_ui.main
```

The app launches in fullscreen kiosk mode by default. Press **Escape** to exit fullscreen.

### Interaction flow

1. **Say the wake word** (default: "Hey Jarvis") -- the face switches to a "listening" expression
2. **Speak your request** -- audio is captured until a silence pause is detected (1.5 s)
3. **Processing** -- speech is transcribed locally via Whisper, then sent to the OpenClaw agent
4. **Response** -- the agent's text streams into the transcript panel, face expressions animate, and any artifact directives load content in the artifact panel
5. **TTS playback** -- the response is read aloud with lip-sync animation on the face
6. **Return to idle** -- the pipeline returns to listening for the wake word

You can also use the **Push to Talk** button at the bottom of the screen to bypass the wake word.

### Keyboard shortcuts

| Key | Action |
|-----|--------|
| Escape | Exit fullscreen mode |

The mouse cursor auto-hides after 3 seconds of inactivity in fullscreen mode.

## Configuration

The config file lives at `~/.openclaw-ui/config.yaml`. You can override the path with the `OPENCLAW_UI_CONFIG` environment variable.

### Full reference

```yaml
agent:
  gateway_url: "http://100.127.118.49:18789"  # OpenClaw Gateway address
  token: "open"                                 # Gateway auth token
  agent_id: "main"                              # OpenClaw agent ID

wake:
  engine: "openwakeword"       # Wake word engine
  model: "hey_jarvis"          # Model name (see openwakeword docs for options)
  threshold: 0.5               # Detection confidence threshold (0.0 - 1.0)

stt:
  engine: "whisper"            # "whisper" (local) or "deepgram" (cloud)
  whisper:
    model: "base.en"           # Whisper model size: tiny.en, base.en, small.en
    device: "cpu"              # "cpu" or "cuda"
  deepgram:
    api_key: ""                # Deepgram API key (required if engine is "deepgram")

tts:
  engine: "piper"              # "piper" (local) or "elevenlabs" (cloud)
  piper:
    model: "en_US-lessac-medium"  # Piper voice model name
  elevenlabs:
    api_key: ""                # ElevenLabs API key (required if engine is "elevenlabs")
    voice_id: ""               # ElevenLabs voice ID (defaults to "Rachel")

ui:
  fullscreen: true             # Launch in fullscreen kiosk mode
  theme: "dark"                # UI theme

audio:
  input_device: null           # Mic device index (null = system default)
  output_device: null          # Speaker device index (null = system default)
  sample_rate: 16000           # Mic capture sample rate in Hz
```

### Choosing STT/TTS engines

| Engine | Type | Pros | Cons |
|--------|------|------|------|
| **whisper** (faster-whisper) | Local STT | No internet needed, free, private | Uses ~300 MB RAM (base.en model) |
| **deepgram** | Cloud STT | Faster, more accurate | Requires API key and internet |
| **piper** | Local TTS | No internet needed, free, fast | Limited voice selection |
| **elevenlabs** | Cloud TTS | Natural-sounding voices | Requires API key, usage-based pricing |

### Listing audio devices

To find the correct device index for `input_device` / `output_device`:

```bash
python -c "import pyaudio; p = pyaudio.PyAudio(); [print(i, p.get_device_info_by_index(i)['name']) for i in range(p.get_device_count())]"
```

## UI Layout

```
┌──────────────────────────────────────────────────┐
│  Status Bar  [● Listening] [● Agent: OK]          │
├────────────────────┬─────────────────────────────┤
│                    │                             │
│   Animated Face    │   Artifact Viewer           │
│   (expressions,    │   (webpages, images,        │
│    lip sync,       │    video, formatted text)   │
│    idle blinks)    │                             │
│                    │                             │
│   ~30% width       │   ~70% width                │
│                    │                             │
├────────────────────┴─────────────────────────────┤
│                                                  │
│   Transcript Panel                               │
│   (scrolling chat - user in blue, agent in       │
│    white, live partial in gray italic)           │
│                                                  │
├──────────────────────────────────────────────────┤
│  [Push to Talk]    Vol ═══════                   │
└──────────────────────────────────────────────────┘
```

## UI Directive Protocol

The agent embeds structured directives in fenced `` ```ui `` code blocks. These are parsed out of the response stream and never shown in the transcript.

### Face expressions

```
Here's what I found!

​```ui
{"action": "expression", "value": "happy"}
​```
```

Available expressions: `neutral`, `happy`, `thinking`, `surprised`, `sad`, `listening`

### Artifact display

| Directive | Example |
|-----------|---------|
| Show webpage | `{"action": "show_webpage", "url": "https://..."}` |
| Show image | `{"action": "show_image", "url": "https://..."}` |
| Show image (base64) | `{"action": "show_image", "base64": "iVBOR..."}` |
| Show video | `{"action": "show_video", "url": "https://..."}` |
| Show text | `{"action": "show_text", "title": "Title", "content": "..."}` |
| Clear panel | `{"action": "clear_artifact"}` |

## Project Structure

```
openclaw_assistant_ui/
├── pyproject.toml                    # Dependencies and project metadata
├── config.example.yaml               # Example configuration
├── skill/
│   └── SKILL.md                      # OpenClaw skill (deploy to gateway host)
├── assets/
│   ├── sounds/                       # Sound effects (reserved)
│   └── styles/
│       └── theme.qss                 # Qt dark theme stylesheet
├── src/openclaw_ui/
│   ├── main.py                       # Entry point
│   ├── config.py                     # YAML config loading
│   ├── app.py                        # QApplication + controller wiring
│   ├── agent/
│   │   ├── client.py                 # HTTP/SSE client for OpenClaw Gateway
│   │   └── parser.py                 # Streaming directive parser
│   ├── voice/
│   │   ├── pipeline.py               # Voice state machine (wake→STT→agent→TTS)
│   │   ├── wake.py                   # OpenWakeWord integration
│   │   ├── stt/
│   │   │   ├── base.py               # STT abstract interface
│   │   │   ├── whisper.py            # faster-whisper local STT
│   │   │   └── deepgram.py           # Deepgram cloud STT
│   │   └── tts/
│   │       ├── base.py               # TTS abstract interface
│   │       ├── piper.py              # Piper local TTS
│   │       └── elevenlabs.py         # ElevenLabs cloud TTS
│   └── ui/
│       ├── main_window.py            # Main window layout
│       ├── transcript_panel.py       # Scrolling chat transcript
│       ├── face_widget.py            # Animated face widget
│       ├── face_renderer.py          # Face drawing + animation logic
│       ├── artifact_panel.py         # Artifact viewer (web/image/video/text)
│       └── status_bar.py             # Status indicators
└── tests/
    ├── test_directive_parser.py
    ├── test_agent_client.py
    └── test_voice_pipeline.py
```

## Voice Pipeline State Machine

```
IDLE ──(wake word detected)──→ LISTENING
LISTENING ──(silence detected)──→ PROCESSING
PROCESSING ──(agent responds)──→ SPEAKING
SPEAKING ──(TTS playback done)──→ IDLE

LISTENING ──(10s timeout)──→ IDLE
Any state ──(error)──→ IDLE
```

- **IDLE**: Microphone is active, wake word detector runs on every audio frame
- **LISTENING**: Audio frames are captured and checked for speech/silence via WebRTC VAD
- **PROCESSING**: Captured audio is transcribed (STT), then sent to the OpenClaw agent
- **SPEAKING**: Agent response is synthesized (TTS) and played back with lip-sync amplitude fed to the face widget

## Threading Model

All heavy work runs off the Qt main thread to keep the UI responsive:

| Thread | Responsibility |
|--------|---------------|
| **Main (Qt)** | UI rendering, signal dispatch, animations |
| **PipelineThread** | Mic capture, wake word detection, STT, TTS playback |
| **AgentWorker** | HTTP/SSE request to OpenClaw Gateway (one per request) |

Cross-thread communication uses Qt signals exclusively, which are thread-safe.

## Running Tests

```bash
pip install -e ".[dev]"
pytest tests/
```

The tests cover the directive parser, agent client helpers, STT/TTS interfaces, and config defaults. They use mocks and do not require audio hardware or a running gateway.

## Raspberry Pi 4 Notes

### Memory budget (4 GB Pi)

| Component | Approximate RAM |
|-----------|----------------|
| faster-whisper (base.en) | ~300 MB |
| Piper TTS (medium voice) | ~100 MB |
| PyQt6 + WebEngine | ~100 MB |
| OpenWakeWord | ~50 MB |
| OS + headroom | ~3.4 GB remaining |

### Recommended Pi config (`/boot/config.txt`)

```
# Allocate enough GPU memory for Qt rendering
gpu_mem=128

# Enable audio output
dtparam=audio=on
```

### Auto-start on boot

Create a systemd user service:

```bash
mkdir -p ~/.config/systemd/user

cat > ~/.config/systemd/user/openclaw-ui.service << 'EOF'
[Unit]
Description=OpenClaw Assistant UI
After=graphical-session.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 -m openclaw_ui.main
Restart=on-failure
RestartSec=5
Environment=DISPLAY=:0
Environment=QT_QPA_PLATFORM=xcb

[Install]
WantedBy=default.target
EOF

systemctl --user daemon-reload
systemctl --user enable openclaw-ui.service
systemctl --user start openclaw-ui.service
```

### Troubleshooting

**No audio input detected**
```bash
# List ALSA capture devices
arecord -l
# Test recording
arecord -d 3 -f S16_LE -r 16000 test.wav && aplay test.wav
```

**PyAudio fails to install**
```bash
sudo apt install portaudio19-dev python3-dev
pip install pyaudio
```

**Qt platform plugin error**
```bash
# Install xcb platform plugin
sudo apt install libxcb-xinerama0 libxcb-cursor0
# Or use wayland if running on Wayland
export QT_QPA_PLATFORM=wayland
```

**Wake word not detecting**
- Lower the `wake.threshold` value in config (e.g., `0.3`)
- Ensure your microphone is not muted: `alsamixer`
- Check that the model name matches an available OpenWakeWord model

**Agent not responding**
- Verify the gateway is reachable: `curl http://100.127.118.49:18789/v1/models`
- Check that `gateway.http.endpoints.chatCompletions.enabled` is `true` in `openclaw.json`
- Verify the token matches: the default is `"open"`

## License

See the project license file for details.
