"""Loopback configuration shared by the launcher and editor."""
import json
import socket
import logging
from air import DATA

DEFAULT_PORT = 8769


def valid(port):
    return type(port) is int and 1024 <= port <= 65535 and port not in {
        1719, 1720, 1723, 2049, 3659, 4045, 5060, 5061, 6000, 6566,
        6665, 6666, 6667, 6668, 6669, 6697, 10080,
    }


def configured(path=DATA / "settings.json"):
    try:
        port = json.loads(path.read_text("utf8")).get("serverPort")
    except (OSError, ValueError, AttributeError):
        return DEFAULT_PORT
    return port if valid(port) else DEFAULT_PORT


def origin(port):
    if not valid(port):
        raise ValueError("Invalid server port.")
    return f"http://127.0.0.1:{port}"


def publish(port, instance, path=DATA / "runtime.json"):
    tmp = path.with_suffix(f".{instance}.tmp")
    try:
        tmp.write_text(json.dumps(dict(port=port, instance=instance)), "utf8")
        tmp.replace(path)
    except OSError as exc:
        logging.warning("Could not publish the active port: %s", exc)
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def unpublish(instance, path=DATA / "runtime.json"):
    try:
        if json.loads(path.read_text("utf8")).get("instance") == instance:
            path.unlink()
    except (OSError, ValueError, AttributeError):
        pass  # Readers check stale markers against the running server.


def reserve(port):
    sock = socket.socket()
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        sock.bind(("127.0.0.1", port))
        return sock
    except OSError:
        sock.close()
        raise


def choose(port):
    while True:
        try:
            return reserve(port)
        except OSError as exc:
            logging.warning("Port %s unavailable (%s). Check for another running copy.", port, exc)
        # Keep the suggested socket reserved while the user decides.
        for offset in range(1, 101):
            candidate = 1024 + (port - 1024 + offset) % 64512
            if not valid(candidate):
                continue
            try:
                suggested = reserve(candidate)
                break
            except OSError:
                continue
        else:
            raise OSError("No available port nearby. Check Data/settings.json.")
        try:
            while True:
                reply = input(f"Enter for {candidate}, another port (1024-65535), or Q to quit. "
                              "This launch only: ").strip()
                if not reply:
                    return suggested
                if reply.lower() == "q":
                    raise SystemExit(0)
                if reply.isdecimal() and len(reply) <= 5 and valid(int(reply)):
                    port = int(reply)
                    break
                logging.warning("Invalid or browser-restricted port.")
        except BaseException:
            suggested.close()
            raise
        suggested.close()
