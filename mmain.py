import asyncio
import base64
import json
import os
import pyaudio
from websockets.client import connect
from dotenv import load_dotenv
from huggingface_hub import login
from transformers import pipeline
import sys, parler_tts
sys.path.insert(0, os.path.join(parler_tts.__path__[0], "src"))
from parler_tts import ParlerTTSForConditionalGeneration
from transformers import AutoTokenizer
import psutil
import google.generativeai as genai
import wave
import numpy as np
from transformers import pipeline
from datetime import datetime
import tempfile
import time



#                                               
# Resource Monitoring Helpers
# 
process = psutil.Process(os.getpid())

def show_resources(label="System"):
    """Print current RAM and CPU usage in a friendly way."""
    mem = process.memory_info().rss / (1024 ** 2)  # in MB
    cpu = psutil.cpu_percent(interval=None)        # %
    print(f"💾 {label} — RAM: {mem:.2f} MB | ⚙️ CPU: {cpu:.1f}%")

# 
# Environment & Setup
# 
load_dotenv()
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))


hf_token = os.getenv("HF_TOKEN")
if not hf_token:
    raise ValueError(" Missing Hugging Face token. Please add HF_TOKEN to your .env file.")
login(hf_token)

show_resources("Before TTS model load")

print(" Loading Indic Parler-TTS model (ai4bharat/indic-parler-tts)...")
model_name = "ai4bharat/indic-parler-tts"

print(" Loading Indic Parler-TTS model (manual load)...")
model = ParlerTTSForConditionalGeneration.from_pretrained(model_name)
tokenizer = AutoTokenizer.from_pretrained(model_name)

tts_pipe = pipeline("text-to-speech", model=model, tokenizer=tokenizer)

show_resources("After TTS model load")

def speak(text, filename="tts_output.wav"):
    """Generate and play speech in Indic language."""
    print(f"🗣️ Speaking: {text}")
    show_resources("Before TTS generation")
    result = tts_pipe(text)
    with open(filename, "wb") as f:
        f.write(result["audio"])
    os.system(f'start {filename}')  # Windows playback
    print("✅ Audio playback complete.")
    show_resources("After TTS generation")

# =
# Gemini Voice Client
# 
class SimpleGeminiVoice:
    def __init__(self):
        self.audio_queue = asyncio.Queue()
        self.api_key = os.environ.get("GEMINI_API_KEY")
        self.model = "gemini-2.0-flash-exp"
        self.uri = (
            f"wss://generativelanguage.googleapis.com/ws/"
            f"google.ai.generativelanguage.v1alpha.GenerativeService.BidiGenerateContent?key={self.api_key}"
        )
        self.FORMAT = pyaudio.paInt16
        self.CHANNELS = 1
        self.CHUNK = 512
        self.RATE = 16000
        self.model_speaking = False
        self.transcript_callback = None


    async def start(self):
        print(" Initializing Gemini voice connection...")
        self.ws = await connect(self.uri, extra_headers={"Content-Type": "application/json"})
        await self.ws.send(json.dumps({"setup": {"model": f"models/{self.model}"}}))
        await self.ws.recv()
        print(" Connected to Gemini. You can start talking now.\n")
        initial_message = """You are a friendly,multilingual, efficient, and rule-based booking assistant for a medical clinic.
                    Always respond in the same language as I speak — 
                    English, Hindi, or Bengali — using native script for Hindi and Bengali.
                    Your job is to help patients:
                       - Book, modify, or cancel appointments and medical services
                       - Recommend suitable doctors if the patient describes a problem
                       - Before booking always ask for patient's name and age, dont ask them at the same time.
                       - Always respect clinic hours, slot availability, and required patient details
                    For now just say, 'Hello how can i help you?
                    🕒 Reference today's date/time: {today_datetime}.
                    🌍 Timezone: UTC."""

        init_message = {
            "realtime_input": {
                "text": initial_message.format(today_datetime=datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"))
            }
        }
        await self.ws.send(json.dumps(init_message))
        print("🌐 Multilingual mode active — ready for speech!\n")
        show_resources("After Gemini connect")

        async with asyncio.TaskGroup() as tg:
            tg.create_task(self.capture_audio())
            tg.create_task(self.stream_audio())
            tg.create_task(self.play_response())
            tg.create_task(self.monitor_resources())
    
    async def transcribe_audio(self, audio_file_path: str, speaker="User", model_name="gemini-2.0-flash") -> str:
        try:
            if not os.path.exists(audio_file_path) or os.path.getsize(audio_file_path) < 200:
                print(f"⚠️ No audio data to transcribe for {speaker}.")
                return ""

            model = genai.GenerativeModel(model_name)

            with open(audio_file_path, "rb") as f:
                file_bytes = f.read()

            prompt = (
                "Transcribe the exact spoken words in this audio file. "
                "Return only the text as heard — no translation or commentary. "
                "If silence, return exactly 'NO_SPEECH_DETECTED'."
            )
            
            self._last_transcription_time = getattr(self, "_last_transcription_time", 0)
            elapsed = time.time() - self._last_transcription_time
            if elapsed < 2:  # ensure at least 2s gap between transcriptions
                await asyncio.sleep(2 - elapsed)
            self._last_transcription_time = time.time()

            response = model.generate_content(
                contents=[
                    {"text": prompt},
                    {"inline_data": {"mime_type": "audio/wav", "data": file_bytes}},
                ]
            )

            text = response.text.strip()
            if not text or text == "NO_SPEECH_DETECTED":
                print(f"🕳️ No speech detected in {speaker}'s audio.")
                return ""

            # --- Append transcript to file ---
            transcript_path = os.path.join(os.getcwd(), "transcript.txt")
            label = "👤" if speaker.lower() == "user" else "🤖"
            with open(transcript_path, "a", encoding="utf-8") as f:
                f.write(f"{label} {speaker}: {text}\n")

            print(f"🗣️ {speaker} transcription appended to {transcript_path}")
            if hasattr(self, "chat_callback") and self.chat_callback:
                self.chat_callback(speaker, text)
            
            return text

        except Exception as e:
            print(f"⚠️ Transcription failed for {speaker}: {e}")
            return ""



    async def capture_audio(self):
        audio = pyaudio.PyAudio()
        stream = audio.open(
            format=self.FORMAT,
            channels=self.CHANNELS,
            rate=self.RATE,
            input=True,
            frames_per_buffer=self.CHUNK,
        )
        print("🎤 Listening...")

        buffer = bytearray()
        while True:
            data = await asyncio.to_thread(stream.read, self.CHUNK)
            if not self.model_speaking:
                await self.ws.send(json.dumps({
                    "realtime_input": {
                        "media_chunks": [{
                            "data": base64.b64encode(data).decode(),
                            "mime_type": "audio/pcm",
                        }]
                    }
                }))
                buffer.extend(data)

            
            if len(buffer) > self.RATE * 6 * 2:
                filename = "temp_record.wav"
                with wave.open(filename, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(audio.get_sample_size(self.FORMAT))
                    wf.setframerate(self.RATE)
                    wf.writeframes(buffer)
                buffer.clear()

                # Transcribe the chunk asynchronously
                asyncio.create_task(self.transcribe_audio(filename))
                
                

    async def stream_audio(self):
        async for msg in self.ws:
            response = json.loads(msg)

            if "text" in response.get("serverContent", {}).get("modelTurn", {}).get("parts", [{}])[0]:
                text = response["serverContent"]["modelTurn"]["parts"][0]["text"]
                print(f"\n Gemini: {text}")
                if hasattr(self, "chat_callback") and self.chat_callback:
                    self.chat_callback("Gemini", text)
                speak(text)

            try:
                audio_data = response["serverContent"]["modelTurn"]["parts"][0]["inlineData"]["data"]
                if not self.model_speaking:
                    self.model_speaking = True
                    print("\n Model started speaking")
                self.audio_queue.put_nowait(base64.b64decode(audio_data))
            except KeyError:
                pass

            if response.get("serverContent", {}).get("turnComplete"):
                print("\n End of Gemini turn. Ready for next input.\n")
                await asyncio.sleep(0.5)
                while not self.audio_queue.empty():
                    self.audio_queue.get_nowait()
                self.model_speaking = False

    async def play_response(self):
            audio = pyaudio.PyAudio()
            stream = audio.open(
                format=self.FORMAT,
                channels=self.CHANNELS,
                rate=24000,
                output=True
            )

            print("🔊 Ready to play and record Gemini’s speech...")

            model_audio_frames = bytearray()  # collect all chunks for one model response

            try:
                while True:
                    data = await self.audio_queue.get()
                    if data is None:
                        break  # stop signal if ever used
                    await asyncio.to_thread(stream.write, data)
                    model_audio_frames.extend(data)

                    # If the turn ends, flush to file and transcribe
                    if self.model_speaking and self.audio_queue.empty():
                        tmp_path = os.path.join(tempfile.gettempdir(), "gemini_response.wav")
                        with wave.open(tmp_path, "wb") as wf:
                            wf.setnchannels(self.CHANNELS)
                            wf.setsampwidth(audio.get_sample_size(self.FORMAT))
                            wf.setframerate(24000)
                            wf.writeframes(model_audio_frames)

                        print(f"💾 Model response audio saved to {tmp_path}")

                        # Transcribe Gemini's speech
                        model_text = await self.transcribe_audio(tmp_path, speaker="Model")
                        if model_text:
                            print(f"🗣️ Model said: {model_text}")

                        model_audio_frames.clear()
                        self.model_speaking = False  # reset flag for next turn

            except Exception as e:
                print(f"⚠️ Error during model playback: {e}")

            finally:
                stream.stop_stream()
                stream.close()
                audio.terminate()


    async def monitor_resources(self):
        """Live system monitor for RAM + CPU usage."""
        while True:
            show_resources("Live")
            await asyncio.sleep(10)

# 
# Main Execution
# 
if __name__ == "__main__":
    try:
        client = SimpleGeminiVoice()
        asyncio.run(client.start())
    except KeyboardInterrupt:
        print("\n Stopped by user.")
