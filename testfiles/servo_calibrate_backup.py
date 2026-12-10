from gpiozero import Servo
from time import sleep

SERVO_PIN = 18

servo = Servo(
    SERVO_PIN,
    initial_value=None,
    min_pulse_width=0.001,
    max_pulse_width=0.002,
    frame_width=0.020
)

def move(pulse):
    servo.value = (pulse - 1500) / 500
    sleep(0.7)
    servo.detach()
    print(f"Target pulse: {pulse} us")

print("=== CabinAID Servo Calibration ===")
print("home  : Center position")
print("left  : Test left position")
print("right : Test right position")
print("1000-2000 : Custom pulse width")
print("quit  : Exit")

try:
    move(1500)

    while True:
        command = input("Command: ").strip().lower()

        if command == "home":
            move(1500)

        elif command == "left":
            move(1300)

        elif command == "right":
            move(1700)

        elif command == "quit":
            break

        elif command.isdigit():
            pulse = int(command)

            if 1000 <= pulse <= 2000:
                move(pulse)
            else:
                print("Pulse outside test range.")

        else:
            print("Unknown command.")

except KeyboardInterrupt:
    pass

finally:
    servo.detach()
    servo.close()
    print("Servo test ended.")
