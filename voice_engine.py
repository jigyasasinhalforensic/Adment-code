import subprocess
from PySide6.QtCore import QThread, Signal


class VoiceListenerThread(QThread):
    """Listens to the microphone in the background using Windows Speech Recognition."""

    listening_started = Signal()
    transcribed = Signal(str)
    error_occurred = Signal(str)

    def run(self):
        self.listening_started.emit()

        # First try Python SpeechRecognition if installed; otherwise use built-in Windows Speech
        try:
            import speech_recognition as sr  # type: ignore

            recognizer = sr.Recognizer()
            with sr.Microphone() as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.4)
                audio = recognizer.listen(source, timeout=6, phrase_time_limit=12)
            text = recognizer.recognize_google(audio).strip()
            if text:
                self.transcribed.emit(text)
            else:
                self.error_occurred.emit("I didn't catch any words. Try speaking a bit closer to the mic.")
            return
        except ImportError:
            pass
        except Exception:
            # Fall through to Windows built-in speech recognizer if offline or PyAudio isn't installed
            pass

        # Built-in Windows System.Speech offline dictation (zero extra pip packages required)
        ps_script = """
        Add-Type -AssemblyName System.Speech
        $rec = New-Object System.Speech.Recognition.SpeechRecognitionEngine
        $rec.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
        $rec.SetInputToDefaultAudioDevice()
        $rec.InitialSilenceTimeout = [TimeSpan]::FromSeconds(6)
        $rec.BabbleTimeout = [TimeSpan]::FromSeconds(6)
        $rec.EndSilenceTimeout = [TimeSpan]::FromSeconds(1.2)
        $result = $rec.Recognize([TimeSpan]::FromSeconds(12))
        if ($result -ne $null -and $result.Text) {
            Write-Output $result.Text
        }
        """

        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=18,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            spoken = (proc.stdout or "").strip()
            if spoken:
                self.transcribed.emit(spoken)
            elif proc.stderr and "No audio input" in proc.stderr:
                self.error_occurred.emit("No active microphone detected on this PC.")
            else:
                self.error_occurred.emit("Nothing heard—click Mic and speak clearly within 6 seconds.")
        except Exception as exc:
            self.error_occurred.emit(f"Voice listener unavailable: {exc}")