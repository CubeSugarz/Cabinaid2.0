
import platform
import socket

print("=== CabinAID Control System ===")
print("System:", platform.system())
print("Architecture:", platform.machine())
print("Hostname:", socket.gethostname())
print("Python version:", platform.python_version())

print("\nCabinAID is online!")
x