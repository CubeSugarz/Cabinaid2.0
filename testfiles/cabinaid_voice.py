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

# Supported items
ITEMS = ["screwdriver", "pen", "apple", "pencil"]

# Generate supported commands
commands = {}

action_words = {
    "store": ["store", "put away"],
    "access": ["access", "retrieve", "get", "get me"]
}

prefixes = ["", "i want to "]
articles = ["", "a ", "the "]

for item in ITEMS:
    for action, verbs in action_words.items():
        for verb in verbs:
            for prefix in prefixes:
                for article in articles:
                    phrase = f"{prefix}{verb} {article}{item}"
                    commands[phrase] = (action, item)

grammar = list(commands) + [
    "confirm",
    "cancel",
    "quit",
    "[unk]"
]

# Initialize voice recognition
SetLogLevel(-1)
model = Model(str(MODEL_PATH))
recognizer = KaldiRecognizer(
    model,
    SAMPLE_RATE,
    json.dumps(grammar)
)

led = LED(LED_PIN)
pending = None
process = None

print("=== CabinAID Control System ===")
print("Supported items:", ", ".join(ITEMS))

try:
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

    print("CabinAID is listening...")

    while True:
        data = process.stdout.read(4000)

        if not data:
            print("Audio stream stopped.")
            break

        if not recognizer.AcceptWaveform(data):
            continue

        result = json.loads(recognizer.Result())
        command = result["text"].strip().lower()

        if not command:
            continue

        print("\nRecognized:", command)

        if command == "quit":
            break

        elif command == "cancel":
            if pending is None:
                print("No pending operation.")
            else:
                pending = None
                led.off()
                print("Operation cancelled.")

        elif command == "confirm":
            if pending is None:
                print("No pending operation.")
            else:
                action, item = pending

                if action == "store":
                    print(f"Storage confirmed: {item}")
                else:
                    print(f"Retrieval confirmed: {item}")

                pending = None
                led.off()
                print("Simulated operation completed.")

        elif command in commands:
            if pending is not None:
                print("Confirm or cancel the current operation first.")
                continue

            pending = commands[command]
            action, item = pending
            led.on()

            print("Action:", action)
            print("Item:", item)
            print("Please say confirm or cancel.")

        else:
            print("Unknown command. No action taken.")

except KeyboardInterrupt:
    pass

finally:
    led.off()
    led.close()

    if process is not None:
        process.terminate()
        process.stdout.close()
        process.wait()

    print("CabinAID stopped.")
