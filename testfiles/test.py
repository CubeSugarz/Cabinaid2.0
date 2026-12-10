
from gpiozero import LED

led = LED(17)

print("=== CabinAID LED Test ===")
print("Type apple, off, or quit.")

try:
    while True:
        command = input("Enter command: ").strip().lower()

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
