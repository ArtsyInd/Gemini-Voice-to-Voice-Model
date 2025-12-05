# 🎙️ Indic Multilingual Voice-to-Voice Assistant (Gemini + AI4Bharat TTS)

This project enables **real-time, multilingual voice conversations** with Google’s Gemini API — enhanced with **Indic Parler-TTS by AI4Bharat** for natural speech synthesis in Indian languages such as **English, Hindi, and Bengali**.

It combines **speech streaming, live translation, and ethical AI voice interaction** — all running locally.

---

## 🚀 Features

- 🧠 **Gemini 2.0 Flash Integration:** Real-time speech comprehension and intelligent response generation.  
- 🔊 **AI4Bharat Indic Parler-TTS:** Converts text responses into natural-sounding voice output in supported Indic languages.  
- 🌐 **Multilingual Understanding:** Automatically interprets and speaks **English**, **Hindi**, **Bengali**, and several other supported Indic languages.  
- 🎧 **Live Microphone Streaming:** Continuously streams your voice to Gemini and gets immediate responses.  
- 💬 **Local Audio Playback:** No internet audio streaming; everything runs securely on your local machine.  
- ⚙️ **Optimized Resource Management:** Monitors RAM and CPU usage, preventing overload and crashes.  
- 🛑 **Safe Exit Handling:** Graceful shutdown with `Ctrl + C` (no corrupted audio threads).

---

## 🧩 Workflow Overview
```mermaid graph TD;
    A[🎙️ User Speaks] --> B[▶ Gemini Realtime API (ASR + LLM)];
    B --> C[🧠 Gemini Generates a Response];
    C --> D[▶ AI4Bharat Indic Parler-TTS Converts Text to Speech];
    D --> E[🔊 Voice Playback (Localized, Multilingual)] 
```

Each step is asynchronous — ensuring **low-latency, full-duplex (simultaneous) conversation**.

---

## ⚙️ Setup & Installation

### 1️⃣ Clone this repository

```bash
git clone https://github.com/yourusername/gemini-voice-to-voice.git
cd gemini-voice-to-voice 
```
2️⃣ Create and activate a virtual environment
```bash python -m venv venv
venv\Scripts\activate      # (on Windows)
# or
source venv/bin/activate   # (on macOS/Linux)
```
3️⃣ Install dependencies
```bash 
pip install -r requirements.txt 
```


💡 Note: If pyaudio fails to install via pip, download the .whl file from https://www.lfd.uci.edu/~gohlke/pythonlibs/#pyaudio 

and install it manually:

```bash
pip install path\to\PyAudio-0.2.13-cp311-cp311-win_amd64.whl
```
## 🔑 Environment Setup

Create a .env file in the project root with:
```bash
HF_TOKEN=your_huggingface_token_here
GEMINI_API_KEY=your_gemini_api_key_here
```
Both keys are required for model access and Gemini connection.


## Usage

Run the main script:
```bash
python mmain.py
```

You should see:
```css
🔄 Initializing Gemini voice connection...
✅ Connected to Gemini. You can start talking now.
🎙️ Listening...
```

Now, speak into your microphone — Gemini will process your speech and reply in your language.
## ⏹️ Stopping the Assistant
Press Ctrl + C in the terminal to gracefully stop the program.
All threads (audio input/output and websocket) will be safely closed.

# 🗣️ Supported Languages

The TTS model currently supports Indic and English languages, including:
- 🇬🇧 English
- 🇮🇳 Hindi
- 🇧🇩 Bengali
- 🇮🇳 Tamil, Telugu, Kannada, Malayalam (experimental)

It automatically adapts to your input language when generating the response.

## 🧠 Credits
- Gemini API — Google DeepMind
- Indic Parler-TTS — AI4Bharat / Bhashini Initiative

## 📈 Resource Usage

Typical footprint (may vary by hardware):

| Component         | Approx RAM              | CPU Load               |

|-------------------|-------------------------|-------------------------|

| Gemini Streaming  | 300–400 MB              | ~10–15%                |

| Indic Parler-TTS  | 1.5–2 GB (initial load) | ~30% during synthesis  |

| **Total (Runtime)** | **~2 GB**               | **Moderate**           |


You can monitor this in real time via the integrated psutil tracker.

## License

[MIT](https://choosealicense.com/licenses/mit/)