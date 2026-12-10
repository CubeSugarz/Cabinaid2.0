import json
import subprocess
from pathlib import Path
from vosk import Model, KaldiRecognizer, SetLogLevel
from gpiozero import LED

# Hardware configuration
MIC_DEVICE = "plughw:1,0"
LED_PIN = 17
SAMPLE_RATE = 16000

MODEL_PATH = Path(__file__).resolve().parent / "vosk-model-small-en-us-0.15"

# Initialize speech recognition
SetLogLevel(-1)
model = Model(str(MODEL_PATH))
grammar = [
    "apple",
    "off",
    "quit",
    "[unk]"
]

recognizer = KaldiRecognizer(
    model,
    SAMPLE_RATE,
    json.dumps(grammar)
)

# Initialize GPIO
led = LED(LED_PIN)
process = None

print("=== CabinAID Voice Control ===")
print("Say 'apple', 'off', or 'quit'.")

try:
    # Capture audio directly using ALSA
    process = subprocess.Popen(
        [
            "arecord",
            "-D", MIC_DEVICE,
            "-f", "S16_LE",
            "-r", str(SAMPLE_RATE),
            "-c", "1",
            "-t", "raw",
            "-q",
            "-"
        ],
        stdout=subprocess.PIPE
    )

    print("Listening...")

    while True:
        data = process.stdout.read(4000)

        if not data:
            print("Audio stream stopped.")
            break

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

    if process is not None:
        process.terminate()
        process.stdout.close()
        process.wait()

    print("Program ended")
