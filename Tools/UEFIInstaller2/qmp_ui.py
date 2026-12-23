"""Control only the QMP endpoint of a QAC-owned qualification guest."""
import argparse
import json
from pathlib import Path
import socket
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("action", choices=("shot", "click", "double", "right", "key", "powerdown", "quit"))
    parser.add_argument("values", nargs="*")
    args = parser.parse_args()
    with socket.create_connection(("127.0.0.1", args.port), timeout=15) as sock:
        stream = sock.makefile("rwb", buffering=0)
        json.loads(stream.readline())

        def command(name, data=None):
            message = {"execute": name}
            if data is not None:
                message["arguments"] = data
            stream.write((json.dumps(message) + "\n").encode())
            while True:
                reply = json.loads(stream.readline())
                if "error" in reply:
                    raise RuntimeError(reply["error"])
                if "return" in reply:
                    return reply["return"]

        def move(x, y):
            events = [{"type": "rel", "data": {"axis": axis, "value": value}}
                      for axis, value in (("x", x), ("y", y)) if value]
            if events:
                command("input-send-event", {"events": events})

        command("qmp_capabilities")
        if args.action == "shot":
            path = str(Path(args.values[0]).resolve())
            command("screendump", {"filename": path, "format": "png"})
        elif args.action in ("click", "double", "right"):
            x, y = map(int, args.values)
            for _ in range(30):
                move(-100, -100)
            move(x, y)
            time.sleep(0.5)
            for _ in range(2 if args.action == "double" else 1):
                for down in (True, False):
                    command("input-send-event", {"events": [
                        {"type": "btn", "data": {"button": "right" if args.action == "right" else "left", "down": down}}]})
                    time.sleep(0.12)
        elif args.action == "key":
            command("human-monitor-command", {"command-line": "sendkey " + args.values[0]})
        else:
            command("system_powerdown" if args.action == "powerdown" else "quit")


if __name__ == "__main__":
    main()
