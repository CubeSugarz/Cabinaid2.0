import json
import subprocess
from pathlib import Path
from vosk import Model, KaldiRecognizer, SetLogLevel
from gpiozero import LED

# Hardware configuration
MIC_DEVICE = "plughw:1,0"
LED_PIN = 17
SAMPLE_RATE = 16000

# Storage configuration
LAYERS = 2
COMPARTMENTS_PER_LAYER = 4
ACTIVE_COMPARTMENTS = (1, 4)
COVER_POSITIONS_PER_LAYER = 1
POSITIONS_PER_LAYER = (
    COMPARTMENTS_PER_LAYER + COVER_POSITIONS_PER_LAYER
)

ITEMS = [
    "screwdriver",
    "pen",
    "apple",
    "pencil",
    "flash drive",
    "coin",
    "banana",
    "battery",
    "charger",
    "cable",
    "wrench",
    "scissors",
    "tape",
    "eraser",
    "ruler",
    "marker",
    "stapler",
    "orange",
    "key",
    "wallet"
]

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "vosk-model-small-en-us-0.15"
INVENTORY_PATH = BASE_DIR / "inventory_prototype.json"

# Generate compartment addresses
slots = [
    f"L{layer}-C{compartment}"
    for layer in range(1, LAYERS + 1)
    for compartment in ACTIVE_COMPARTMENTS
]


def load_inventory():
    if not INVENTORY_PATH.exists():
        return {slot: None for slot in slots}

    inventory = json.loads(INVENTORY_PATH.read_text())

    if not isinstance(inventory, dict):
        raise ValueError("Invalid inventory file.")

    if set(inventory) != set(slots):
        raise ValueError("Inventory configuration mismatch.")

    occupied = []

    for item in inventory.values():
        if item is not None:
            if not isinstance(item, str) or item not in ITEMS:
                raise ValueError("Invalid stored item.")
            occupied.append(item)

    if len(occupied) != len(set(occupied)):
        raise ValueError("Duplicate inventory entries.")

    return inventory


def save_inventory(inventory):
    temp_path = INVENTORY_PATH.with_suffix(".tmp")
    temp_path.write_text(json.dumps(inventory, indent=4))
    temp_path.replace(INVENTORY_PATH)


def show_inventory():
    print("\n=== CURRENT INVENTORY ===")

    for slot, item in inventory.items():
        print(f"{slot}: {item or 'EMPTY'}")

    used = sum(item is not None for item in inventory.values())

    print(f"Occupied: {used}/{len(slots)}")
    print(f"Available: {len(slots) - used}")


# Load saved inventory
inventory = load_inventory()

# Generate voice commands
commands = {}

action_words = {
    "store": ["store", "put away"],
    "access": ["access", "retrieve", "get", "get me"]
}

for item in ITEMS:
    for action, verbs in action_words.items():
        for verb in verbs:
            for prefix in ["", "i want to "]:
                for article in ["", "a ", "an ", "the "]:
                    phrase = f"{prefix}{verb} {article}{item}"
                    commands[phrase] = (action, item)

grammar = list(commands) + [
    "confirm",
    "cancel",
    "show inventory",
    "quit",
    "[unk]"
]

# Wake-word configuration
START_COMMANDS = ("cabin aid start", "cabin aide start")
OFF_COMMANDS = ("cabin aid off", "cabin aide off")

standby_grammar = (
    list(START_COMMANDS) +
    list(OFF_COMMANDS) +
    ["[unk]"]
)

active_grammar = (
    grammar +
    list(START_COMMANDS) +
    list(OFF_COMMANDS)
)

active = False

# Initialize Vosk
SetLogLevel(-1)
model = Model(str(MODEL_PATH))

recognizer = KaldiRecognizer(
    model,
    SAMPLE_RATE,
    json.dumps(standby_grammar)
)

led = LED(LED_PIN)
pending = None
process = None

print("=== CabinAID Inventory System ===")
print("Supported items:", ", ".join(ITEMS))
show_inventory()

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

    print("\nCabinAID is in STANDBY mode.")
    print("Say 'CabinAID start' to activate.")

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

        # Wake-word activation
        if not active:
            if command in START_COMMANDS:
                active = True

                recognizer = KaldiRecognizer(
                    model,
                    SAMPLE_RATE,
                    json.dumps(active_grammar)
                )

                print("CabinAID activated.")
                print("Ready to receive commands.")

            continue

        # Return to standby
        if command in OFF_COMMANDS:
            if pending is not None:
                print("Pending operation cancelled.")
                print("Inventory unchanged.")

            pending = None
            led.off()
            active = False

            recognizer = KaldiRecognizer(
                model,
                SAMPLE_RATE,
                json.dumps(standby_grammar)
            )

            print("CabinAID is in STANDBY mode.")
            print("Say 'CabinAID start' to activate.")
            continue

        if command in START_COMMANDS:
            print("CabinAID is already active.")
            continue

        if command == "quit":
            break

        elif command == "show inventory":
            show_inventory()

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
                continue

            action, item, slot = pending
            updated = inventory.copy()

            if action == "store":
                updated[slot] = item
            else:
                updated[slot] = None

            # Save before committing the operation
            try:
                save_inventory(updated)
            except OSError as error:
                print("Inventory could not be saved:", error)
                print("Retry confirmation or cancel.")
                continue

            inventory = updated

            if action == "store":
                print(f"Stored {item} in {slot}.")
            else:
                print(f"Retrieved {item} from {slot}.")

            pending = None
            led.off()

            print("Inventory saved.")
            show_inventory()

        elif command in commands:
            if pending is not None:
                print("Confirm or cancel first.")
                continue

            action, item = commands[command]

            existing_slot = next(
                (slot for slot, value in inventory.items()
                 if value == item),
                None
            )

            if action == "store":
                if existing_slot is not None:
                    print(f"{item} is already in {existing_slot}.")
                    continue

                slot = next(
                    (slot for slot, value in inventory.items()
                     if value is None),
                    None
                )

                if slot is None:
                    print("All compartments are occupied.")
                    continue

            else:
                if existing_slot is None:
                    print(f"{item} is not in storage.")
                    continue

                slot = existing_slot

            pending = (action, item, slot)

            print("Action:", action)
            print("Item:", item)
            print("Target compartment:", slot)

            # Temporary substitute for motor movement
            led.on()

            if action == "store":
                print("Place the item inside.")
            else:
                print("Remove the item.")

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
