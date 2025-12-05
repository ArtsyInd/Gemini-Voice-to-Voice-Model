import threading
import time
import os
import sys
import customtkinter as ctk
from tkinter import messagebox, scrolledtext

import mmain


class GeminiLauncher(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("🎙 Gemini Voice — Launcher")
        self.geometry("820x560")
        self.resizable(False, False)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        # top row: status + TTS toggle
        top_frame = ctk.CTkFrame(self, corner_radius=12)
        top_frame.pack(fill="x", padx=16, pady=(16, 8))

        self.status_var = ctk.StringVar(value="Idle")
        self.status_label = ctk.CTkLabel(top_frame, textvariable=self.status_var, font=("Segoe UI", 13))
        self.status_label.pack(side="left", padx=12, pady=12)

        self.tts_var = ctk.BooleanVar(value=True)
        self.tts_toggle = ctk.CTkCheckBox(top_frame, text="🔊 Speak Gemini responses (Indic TTS)", variable=self.tts_var, command=self._toggle_tts)
        self.tts_toggle.pack(side="right", padx=12)

        # center: chat area (scrollable)
        self.chat_box = scrolledtext.ScrolledText(self, wrap="word", font=("Segoe UI", 11), bg="#0f172a", fg="#e6eef8")
        self.chat_box.pack(fill="both", expand=True, padx=16, pady=(0, 8))
        self._append_chat("System", "Welcome — press Start to begin the Gemini voice assistant.")

        # bottom: buttons
        bottom = ctk.CTkFrame(self, corner_radius=12)
        bottom.pack(fill="x", padx=16, pady=(0, 16))

        self.start_btn = ctk.CTkButton(bottom, text="▶️ Start", command=self.start_client, width=140)
        self.start_btn.pack(side="left", padx=12, pady=12)

        self.stop_btn = ctk.CTkButton(bottom, text="⏹ Stop", command=self.stop_client, width=140, fg_color="#ef4444")
        self.stop_btn.pack(side="left", padx=12, pady=12)

        self.clear_btn = ctk.CTkButton(bottom, text="Clear Chat", command=self._clear_chat, width=120)
        self.clear_btn.pack(side="right", padx=12, pady=12)

        # client/thread state
        self.client = None
        self.client_thread = None
        self._orig_speak = getattr(mmain, "speak", None)  
        self._patch_speak() 

    # ----- UI helpers -----
    def _append_chat(self, who: str, text: str):
        ts = time.strftime("%H:%M:%S")
        self.chat_box.insert("end", f"[{ts}] {who}: {text}\n\n")
        self.chat_box.see("end")

    def _clear_chat(self):
        self.chat_box.delete("1.0", "end")

    def _set_status(self, s: str):
        self.status_var.set(s)

    # ----- TTS toggling (monkey-patch mmain.speak) -----
    def _patch_speak(self):
        """
        Replace mmain.speak with wrapper that respects self.tts_var.
        If original speak does not exist, do nothing.
        """
        if self._orig_speak is None:
            return

        def speak_wrapper(text, filename="tts_output.wav"):
            # Only speak if checkbox is on
            if self.tts_var.get():
                try:
                    self._orig_speak(text, filename)
                except Exception as e:
                    # Show error in UI but do not crash the client
                    self._append_chat("System", f"TTS error: {e}")
            else:
                # If TTS disabled, just log the message to the chat window
                self._append_chat("Gemini (silent)", text)

        # monkey-patch into mmain module
        mmain.speak = speak_wrapper

    def _toggle_tts(self):
        self._patch_speak()
        self._append_chat("System", f"TTS {'enabled' if self.tts_var.get() else 'disabled'}")

    # ----- Start / Stop handlers -----
    def start_client(self):
        if self.client_thread and self.client_thread.is_alive():
            messagebox.showinfo("Already running", "Gemini client is already running.")
            return

        self._append_chat("System", "Starting Gemini client...")
        self._set_status("Starting...")

        # create a fresh SimpleGeminiVoice instance from mmain
        self.client = mmain.SimpleGeminiVoice()

       
        try:
            if hasattr(self.client, "ui_callback"):
                self.client.ui_callback = lambda s: self._append_chat("System", s)
            if hasattr(self.client, "chat_callback"):
                self.client.chat_callback = lambda who, msg: self._append_chat(who, msg)
            if hasattr(self.client, "transcript_callback"):
                self.client.transcript_callback = lambda who, msg=None: (self._append_chat(who, msg)
            )
        except Exception:
            pass

        
        def run_client():
            try:
                import asyncio
                asyncio.run(self.client.start())
            except Exception as e:
                # show error in UI
                self._append_chat("System", f"Client thread error: {e}")
            finally:
                # mark stopped
                self._append_chat("System", "Client thread exited.")
                self._set_status("Stopped")

        self.client_thread = threading.Thread(target=run_client, daemon=True)
        self.client_thread.start()

        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self._set_status("Running — Listening")

    def stop_client(self):
        """Attempt graceful stop, then force exit if it doesn't stop in time."""
        if not (self.client and self.client_thread):
            self._append_chat("System", "Client is not running.")
            return

        self._append_chat("System", "Stopping client... attempting graceful shutdown.")
        
        try:
            if hasattr(self.client, "should_run"):
                self.client.should_run = False
            # If websocket object exists, try closing 
            if hasattr(self.client, "ws") and getattr(self.client, "ws", None):
                try:
                    # attempt to close the ws with a separate asyncio loop if possible (best-effort).
                    import asyncio
                    coro = self.client.ws.close()
                    asyncio.run(coro)
                except Exception:
                    pass
        except Exception:
            pass

        # wait a short time for the thread to finish
        wait_seconds = 4.0
        t0 = time.time()
        while self.client_thread.is_alive() and (time.time() - t0) < wait_seconds:
            time.sleep(0.2)

        if self.client_thread.is_alive():
            # last-resort: force quit to avoid machine hang (we used this earlier as well)
            self._append_chat("System", "Graceful shutdown timed out — forcing exit.")
            # flush UI and exit entire process; this ensures no background loops stay alive
            self.update()  # flush UI
            os._exit(0)
        else:
            self._append_chat("System", "Client stopped gracefully.")
            self.start_btn.configure(state="normal")
            self.stop_btn.configure(state="disabled")
            self._set_status("Stopped")

    def on_closing(self):
        if self.client_thread and self.client_thread.is_alive():
            if messagebox.askokcancel("Quit", "Client is running. Quit anyway?"):
                # ensure we stop everything
                try:
                    if hasattr(self.client, "should_run"):
                        self.client.should_run = False
                except Exception:
                    pass
                time.sleep(0.2)
                os._exit(0)
        else:
            self.destroy()


# ---------- main ----------
def main():
    app = GeminiLauncher()
    # stop button initially disabled (client not running)
    app.stop_btn.configure(state="disabled")
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()


if __name__ == "__main__":
    main()
