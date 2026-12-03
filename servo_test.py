from gpiozero import Servo
from time import sleep

SERVO_PIN = 18

servo = Servo(
    SERVO_PIN,
    initial_value=0,
    min_pulse_width=0.001,
    max_pulse_width=0.002,
    frame_width=0.020
)

def move(pulse):
    servo.value = (pulse - 1500) / 500
    sleep(0.7)
    print(f"Pulse width: {pulse} us")

print("=== CabinAID SG90 Servo Test ===")
print("home  - Center position")
print("left  - Test left position")
print("right - Test right position")
print("quit  - Exit")

try:
    move(1500)

    while True:
        command = input("Command: ").strip().lower()

        if command == "home":
            move(1500)

        elif command == "left":
            move(1100)

        elif command == "right":
            move(1900)

        elif command == "quit":
            break

        else:
            print("Unknown command")

except KeyboardInterrupt:
    pass

finally:
    servo.detach()
    servo.close()
    print("Servo test ended.")
