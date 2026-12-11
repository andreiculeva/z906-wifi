"""Send one IR POWER press from the ESP32 (aim its top at the console's front).

The console should switch on or off, exactly like the remote's power button.
Result is also written to ir_test.log next to this script.
"""
import os
import time

from flash_esp32 import ask, find_port

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "ir_test.log"), "w", encoding="utf-8") as log:
    port = find_port()
    if not port:
        msg = "ESP32 not found on USB."
    else:
        before = ask(port, "state")
        ask(port, "ir test")
        time.sleep(4)
        after = ask(port, "state")
        b = before.get("console") if before else None
        a = after.get("console") if after else None
        msg = f"console on before: {b}, after: {a} -> " + (
            "IR WORKS" if b is not None and a is not None and a != b else
            "console did not react (aim the ESP32's top at the console front, closer)")
    print(msg)
    log.write(msg + "\n")
