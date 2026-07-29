# Arisa

Arisa is a lightweight Windows voice assistant with a configurable wake word,
Groq-hosted speech recognition and chat completion, local text-to-speech, and a
system-tray interface.

## Features

- Voice mode with wake-word detection and follow-up questions
- Text mode for testing without a microphone
- Groq Whisper transcription and configurable chat model
- Local speech output through `pyttsx3`
- Always-on-top answer window and tray-menu controls
- Chinese-first prompts with configurable recognition language

## Requirements

- Python 3.10 or newer
- Windows for the included launch scripts and tray-oriented workflow
- A microphone for voice mode
- A [Groq API key](https://console.groq.com/keys)

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env`:

```dotenv
GROQ_API_KEY=gsk_your_api_key_here
GROQ_MODEL=llama-3.3-70b-versatile
```

Do not commit `.env` or a real API key.

## Usage

Voice and tray mode:

```powershell
python arisa.py
```

Text-only mode:

```powershell
python arisa.py --text
```

Custom wake word or model:

```powershell
python arisa.py --wake-word assistant --model llama-3.3-70b-versatile
```

## How it works

1. The microphone input is transcribed through Groq's Whisper endpoint.
2. The transcript is matched against the configured wake word.
3. The follow-up question is sent to the selected chat model.
4. The response appears in a small desktop window and is spoken locally.

Audio transcription and chat requests are processed by an external service.
Avoid using the assistant with sensitive conversations or data.

## Limitations

- Wake-word detection currently depends on remote transcription rather than an
  on-device keyword model.
- The desktop UI and launch scripts are Windows-oriented.
- Conversation state is not persisted between sessions.

## License

No license has been specified. The source is available for portfolio review.
