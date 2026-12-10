
import json
import queue
import sounddevice as sd

from pathlib import Path
from vosk import Model, KaldiRecognizer, SetLogLevel
from gpiozero import LED

MIC_DEVICE = 1
LED_PIN = 17

MODEL_PATH = Path(__file__).resolve().parent / "vosk-model-small-en-us-0.15"

audio_queue = queue.Queue()

device_info = sd.query_devices(MIC_DEVICE, "input")
SAMPLE_RATE = 16000
SetLogLevel(-1)
model = Model(str(MODEL_PATH))
recognizer = KaldiRecognizer(model, SAMPLE_RATE)

led = LED(LED_PIN)


def audio_callback(indata, frames, time, status):
    if status:
        print(status)

    audio_queue.put(bytes(indata))


print("=== CabinAID Voice Control ===")
print("Microphone:", device_info["name"])
print("Sample rate:", SAMPLE_RATE)
print("Say 'apple', 'off', or 'quit'.")

try:
    with sd.RawInputStream(
        device=MIC_DEVICE,
        samplerate=SAMPLE_RATE,
        blocksize=4000,
        latency="high",
        dtype="int16",
        channels=1,
        callback=audio_callback
    ):
        print("\nListening...\n")

        while True:
            data = audio_queue.get()

            if recognizer.AcceptWaveform(data):
                result = json.loads(recognizer.Result())
                command = result["text"].strip().lower()

                if not command:
                    continue

                print("Recognized:", command)

                if command == "apple":
                    led.on()
                    print("LED turned ON")

                elif command == "off":
                    led.off()
                    print("LED turned OFF")

                elif command == "quit":
                    break

                else:
                    print("Unknown command")

except KeyboardInterrupt:
    pass

finally:
    led.off()
    led.close()
    print("Program ended")

