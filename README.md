# 🎙️ VoiceFlow — Text to Speech & Speech to Text

A full-stack web application for **Text-to-Speech (TTS)** and **Speech-to-Text (STT)** built with Python Flask and a dark glassmorphism UI.

---

## ✨ Features

- 🔊 **Text to Speech** — Type text and hear it spoken using browser voices (Web Speech API)
- 🎤 **Speech to Text** — Record your voice and get it transcribed via **OpenAI Whisper** (runs locally, no API key)
- 🎛️ Voice, speed, and pitch controls for TTS
- 📋 Copy transcript / send transcript to TTS with one click
- 🌊 Live animated wave visualizer while speaking
- 🎨 Dark glassmorphism UI

---

## 📁 Project Structure

```
voiceflow/
├── app.py                  ← Flask backend (TTS + STT routes)
├── requirements.txt        ← Python dependencies
├── templates/
│   └── index.html          ← Main UI (HTML + JS)
├── static/
│   └── style.css           ← Styling
└── README.md
```

---

## 🚀 Getting Started

### Prerequisites

- Python 3.8+
- pip
- **ffmpeg** installed and on PATH (required for STT audio conversion)
- Google Chrome or Microsoft Edge

---

### Step 1 — Install ffmpeg

```bash
# Using conda (recommended):
conda install -c conda-forge ffmpeg

# Verify:
ffmpeg -version
```

---

### Step 2 — Install Python Dependencies

```bash
pip install flask gTTS SpeechRecognition pydub openai-whisper
```

Or:

```bash
pip install -r requirements.txt
```

---

### Step 3 — Run the App

```bash
python app.py
```

Output:

```
==================================================
  VoiceFlow — Text ↔ Speech App
==================================================
  TTS route : POST /api/tts
  STT route : POST /api/stt
  Voices    : GET  /api/voices
  STT check : GET  /api/stt/status
  Running at: http://127.0.0.1:5000
==================================================
```

---

### Step 4 — Open in Browser

```
http://127.0.0.1:5000
```

> ⚠️ Use **Google Chrome** or **Microsoft Edge** — required for `MediaRecorder` audio capture.

---

## 🎛️ How to Use

### 🔊 Text to Speech

1. Type or paste text in the textarea
2. Select a voice from the dropdown
3. Adjust **Speed** and **Pitch** sliders
4. Click **"Speak Now"** — the wave visualizer animates while speaking
5. Click **"Stop Speaking"** to cancel

### 🎤 Speech to Text

1. Click the **🎤 mic button** to start recording
2. Speak clearly (English)
3. Click **⏹ stop** — audio is sent to the backend
4. Whisper transcribes it locally and the text appears on screen
5. Use **"Copy Text"** or **"Send to Text-to-Speech"**

> 💡 **First request is slow** (~10–20s) — Whisper loads its model once on startup. Subsequent requests are faster.

---

## 🌐 API Endpoints

| Method | Endpoint            | Description                              |
|--------|---------------------|------------------------------------------|
| GET    | `/`                 | Serves the main web app                  |
| POST   | `/api/tts`          | Text → MP3 audio (gTTS)                  |
| POST   | `/api/stt`          | Audio file → transcribed text (Whisper)  |
| GET    | `/api/voices`       | List of supported languages              |
| GET    | `/api/stt/status`   | Check if STT libraries are installed     |

### POST `/api/tts`
```json
{ "text": "Hello world", "lang": "en" }
```
Returns: `audio/mpeg` stream

### POST `/api/stt`
```
multipart/form-data
  audio: <audio blob>   (webm / ogg / wav)
  lang:  "en-US"        (optional)
```
Returns: `{ "text": "transcribed words", "lang": "en-US" }`

---

## 🧰 Tech Stack

| Layer    | Technology                        |
|----------|-----------------------------------|
| Backend  | Python 3 + Flask                  |
| Frontend | HTML5 + CSS3 + Vanilla JS         |
| TTS      | Web Speech API + gTTS (server)    |
| STT      | OpenAI Whisper `small` (local)    |
| Audio    | pydub + ffmpeg (format conversion)|

---

## 🛠️ Troubleshooting

| Problem | Solution |
|---------|----------|
| STT returns 422 / no speech detected | Speak louder; raise Windows mic volume to 100% in Settings → Sound |
| `ffmpeg not found` | Install via `conda install -c conda-forge ffmpeg` |
| First STT request very slow | Normal — Whisper downloads & loads the model (~460MB) once |
| Mic button does nothing | Allow microphone permissions in your browser |
| Port 5000 in use | Change `port=5000` to `port=5001` in `app.py` |
| `ModuleNotFoundError` | Run `pip install flask gTTS openai-whisper pydub SpeechRecognition` |

---

## 📦 Dependencies

```
flask>=2.3.0
gTTS>=2.3.1
SpeechRecognition
pydub
openai-whisper
```

---

## 📝 Notes

- **TTS** uses the browser's `window.speechSynthesis` — no API key, works offline
- **STT** uses OpenAI Whisper running **locally on your machine** — no internet required for transcription, no data sent to external servers
- Whisper `small` model (~460MB) downloads automatically to `~/.cache/whisper/` on first use

---

## 📄 License

MIT License — free to use, modify, and distribute.

---

Made with ❤️ using Flask + OpenAI Whisper + Web Speech API
