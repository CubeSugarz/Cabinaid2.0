from gpiozero import Servo
from time import sleep

SERVO_PIN = 18
MIN_PULSE = 600
MAX_PULSE = 2400
HOME_PULSE = 1500

servo = Servo(
    SERVO_PIN,
    initial_value=None,
    min_pulse_width=MIN_PULSE / 1000000,
    max_pulse_width=MAX_PULSE / 1000000,
    frame_width=0.020
)

current = HOME_PULSE

def move(pulse):
    global current

    if not MIN_PULSE <= pulse <= MAX_PULSE:
        print("Outside test range.")
        return

    current = pulse

    servo.value = (
        2 * (pulse - MIN_PULSE)
        / (MAX_PULSE - MIN_PULSE) - 1
    )

    sleep(0.7)
    servo.detach()
    print(f"Pulse width: {pulse} us")

print("=== SG90 Extended Calibration ===")
print("home : Center")
print("left : Decrease pulse by 50 us")
print("right: Increase pulse by 50 us")
print("600-2400: Custom pulse")
print("quit : Exit")

try:
    move(HOME_PULSE)

    while True:
        command = input("Command: ").strip().lower()

        if command == "home":
            move(HOME_PULSE)

        elif command == "left":
            move(current - 50)

        elif command == "right":
            move(current + 50)

        elif command == "quit":
            break

        elif command.isdigit():
            move(int(command))

        else:
            print("Unknown command.")

except KeyboardInterrupt:
    pass

finally:
    servo.detach()
    servo.close()
    print("Calibration ended.")
