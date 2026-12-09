import json
import subprocess
from pathlib import Path
from time import sleep
from gpiozero import LED, Servo
from vosk import Model, KaldiRecognizer, SetLogLevel


# ==========================================
# HARDWARE CONFIGURATION
# ==========================================

LED_PIN = 17
SERVO_PIN = 18

MIC_DEVICE = "plughw:1,0"
SAMPLE_RATE = 16000

MIN_PULSE = 600
MAX_PULSE = 2400
HOME_PULSE = 1500
MOVE_TIME = 1.0

COMPARTMENT_PULSES = {
    "L1-C1": 700,
    "L1-C4": 2300,
    "L2-C1": 700,
    "L2-C4": 2300
}

SLOTS = list(COMPARTMENT_PULSES)


# ==========================================
# FILE CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

MODEL_PATH = BASE_DIR / "vosk-model-small-en-us-0.15"
INVENTORY_PATH = BASE_DIR / "inventory_shared.json"


# ==========================================
# SUPPORTED ITEMS
# ==========================================

ITEMS = [
    "screwdriver", "pen", "apple", "pencil",
    "flash drive", "coin", "banana", "battery",
    "charger", "cable", "wrench", "scissors",
    "tape", "eraser", "ruler", "marker",
    "stapler", "orange", "key", "wallet",
    "chapstick", "card", "keychain"
]


# ==========================================
# INVENTORY MANAGEMENT
# ==========================================

def load_inventory():
    if not INVENTORY_PATH.exists():
        return {slot: None for slot in SLOTS}

    with INVENTORY_PATH.open("r") as file:
        data = json.load(file)

    if not isinstance(data, dict) or set(data) != set(SLOTS):
        raise ValueError("Invalid inventory structure.")

    occupied = [item for item in data.values()
                if item is not None]

    if any(item not in ITEMS for item in occupied):
        raise ValueError("Unknown inventory item.")

    if len(occupied) != len(set(occupied)):
        raise ValueError("Duplicate inventory items.")

    return data


def save_inventory(data):
    temp = INVENTORY_PATH.with_suffix(".tmp")

    with temp.open("w") as file:
        json.dump(data, file, indent=4)

    temp.replace(INVENTORY_PATH)


def show_inventory(data):
    print("\n=== INVENTORY ===")

    for slot, item in data.items():
        print(f"{slot}: {item or 'EMPTY'}")

    used = sum(item is not None
               for item in data.values())

    print(f"Occupied: {used}/{len(SLOTS)}")
    print("=================\n")


# ==========================================
# VOICE COMMAND GRAMMAR
# ==========================================

START_COMMANDS = [
    "cabin aid start",
    "cabin aide start"
]

OFF_COMMANDS = [
    "cabin aid off",
    "cabin aide off"
]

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

ITEM_ALIASES = {
    "chapstick": ["chap stick", "lip balm"],
    "keychain": ["key chain"]
}

for phrase, command in list(commands.items()):
    action, item = command

    for alias in ITEM_ALIASES.get(item, []):
        alternative = phrase.removesuffix(item) + alias
        commands[alternative] = (action, item)

standby_grammar = START_COMMANDS + ["[unk]"]

active_grammar = list(commands) + [
    "confirm",
    "cancel",
    "show inventory",
    "clear inventory",
    "quit",
    "[unk]"
] + START_COMMANDS + OFF_COMMANDS


# ==========================================
# SERVO CONTROL
# ==========================================

def move_servo(servo, pulse):
    if not 700 <= pulse <= 2300:
        raise ValueError("Unsafe target pulse.")

    value = (
        2 * (pulse - MIN_PULSE)
        / (MAX_PULSE - MIN_PULSE) - 1
    )

    print(f"Servo moving to {pulse} us")

    servo.value = value

    sleep(MOVE_TIME)

    # Release PWM after movement.
    servo.detach()

    print("Servo movement command completed.")


def move_home(servo):
    print("Returning to home position.")
    move_servo(servo, HOME_PULSE)


# ==========================================
# MAIN SYSTEM
# ==========================================

def main():
    inventory = load_inventory()

    SetLogLevel(-1)

    print("Loading Vosk model...")
    model = Model(str(MODEL_PATH))

    def make_recognizer(grammar):
        return KaldiRecognizer(
            model,
            SAMPLE_RATE,
            json.dumps(grammar)
        )

    recognizer = make_recognizer(standby_grammar)

    active = False
    pending = None
    process = None

    with LED(LED_PIN, initial_value=False) as led, Servo(
        SERVO_PIN,
        initial_value=None,
        min_pulse_width=MIN_PULSE / 1000000,
        max_pulse_width=MAX_PULSE / 1000000,
        frame_width=0.020
    ) as servo:

        try:
            print("\n=== CabinAID Shared Servo Prototype ===")

            move_home(servo)
            show_inventory(inventory)

            process = subprocess.Popen(
                [
                    "arecord",
                    "-D", MIC_DEVICE,
                    "-f", "S16_LE",
                    "-r", str(SAMPLE_RATE),
                    "-c", "1",
                    "-t", "raw",
                    "-q", "-"
                ],
                stdout=subprocess.PIPE
            )

            print("STANDBY: Say 'CabinAID start'")

            while True:
                audio = process.stdout.read(4000)

                if not audio:
                    print("Microphone stream ended.")
                    break

                if not recognizer.AcceptWaveform(audio):
                    continue

                result = json.loads(recognizer.Result())
                text = result.get("text", "").strip().lower()

                if not text:
                    continue

                print(f"Heard: {text}")

                # --------------------------
                # STANDBY MODE
                # --------------------------

                if not active:
                    if text in START_COMMANDS:
                        active = True
                        led.on()

                        recognizer = make_recognizer(
                            active_grammar
                        )

                        print("CabinAID ACTIVE")

                    continue

                # --------------------------
                # POWER / ACTIVATION
                # --------------------------

                if text in OFF_COMMANDS:
                    if pending is not None:
                        print("Confirm or cancel first.")
                        continue

                    move_home(servo)

                    led.off()
                    active = False

                    recognizer = make_recognizer(
                        standby_grammar
                    )

                    print("CabinAID STANDBY")
                    continue

                if text in START_COMMANDS:
                    print("CabinAID is already active.")
                    continue

                if text == "quit":
                    if pending is not None:
                        print("Confirm or cancel first.")
                        continue

                    move_home(servo)
                    break

                if text == "show inventory":
                    show_inventory(inventory)
                    continue

                # --------------------------
                # CANCEL OPERATION
                # --------------------------

                if text == "clear inventory":
                    if pending is not None:
                        print("Confirm or cancel first.")
                        continue

                    if all(item is None for item in inventory.values()):
                        print("Inventory is already empty.")
                        continue

                    pending = ("clear", None, None)

                    print("WARNING: Clear all inventory?")
                    print("Say 'confirm' to clear all compartments.")
                    print("Say 'cancel' to keep existing inventory.")
                    continue

                if text == "cancel":
                    if pending is None:
                        print("No pending operation.")
                        continue

                    print("Operation cancelled.")

                    if pending[0] != "clear":
                        move_home(servo)

                    pending = None
                    continue

                # --------------------------
                # CONFIRM OPERATION
                # --------------------------

                if text == "confirm":
                    if pending is None:
                        print("No pending operation.")
                        continue

                    action, item, slot = pending

                    if action == "clear":
                        updated = {s: None for s in SLOTS}

                        try:
                            backup = INVENTORY_PATH.with_name(
                                "inventory_shared.before_clear.json"
                            )

                            backup.write_text(
                                json.dumps(inventory, indent=4)
                            )

                            save_inventory(updated)

                        except OSError as error:
                            print(f"Inventory reset failed: {error}")
                            print("Operation remains pending.")
                            continue

                        inventory = updated
                        pending = None

                        print("All inventory cleared.")
                        print("Previous inventory backed up.")
                        show_inventory(inventory)
                        continue

                    updated = inventory.copy()

                    if action == "store":
                        updated[slot] = item
                    else:
                        updated[slot] = None

                    try:
                        save_inventory(updated)

                    except OSError as error:
                        print(f"Inventory save failed: {error}")
                        print("Operation remains pending.")
                        continue

                    inventory = updated
                    pending = None

                    print(f"Confirmed: {action} {item}")

                    move_home(servo)
                    show_inventory(inventory)

                    continue

                # --------------------------
                # STORE / RETRIEVE
                # --------------------------

                if text not in commands:
                    continue

                if pending is not None:
                    print("Confirm or cancel first.")
                    continue

                action, item = commands[text]

                if action == "store":

                    if item in inventory.values():
                        print(f"{item} is already stored.")
                        continue

                    slot = next(
                        (
                            s for s in SLOTS
                            if inventory[s] is None
                        ),
                        None
                    )

                    if slot is None:
                        print("Storage is full.")
                        continue

                else:
                    slot = next(
                        (
                            s for s in SLOTS
                            if inventory[s] == item
                        ),
                        None
                    )

                    if slot is None:
                        print(f"{item} was not found.")
                        continue

                print(f"\nAction: {action}")
                print(f"Item: {item}")
                print(f"Compartment: {slot}")
                print(f"Use layer {slot[1]} only.")
                print("Both layers rotate together.")

                move_servo(
                    servo,
                    COMPARTMENT_PULSES[slot]
                )

                pending = (action, item, slot)

                if action == "store":
                    print(f"Place the {item} inside.")
                else:
                    print(f"Remove the {item}.")

                print("Say 'confirm' when finished.")
                print("To cancel, restore the original")
                print("contents first, then say 'cancel'.")

        except KeyboardInterrupt:
            print("\nManual shutdown.")

            if pending is not None:
                print("WARNING: Operation was not confirmed.")
                print("Check physical inventory before restarting.")

        finally:
            led.off()
            servo.detach()

            if process is not None:
                if process.poll() is None:
                    process.terminate()

                process.stdout.close()

                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()

            print("CabinAID stopped.")


if __name__ == "__main__":
    main()
