"""Single-pass local service checks and bounded recovery."""
import argparse
import json
import os
import socket
import tempfile
import time
from datetime import datetime
from pathlib import Path


def is_quiet_hour(now_ts: float, quiet_hours: list[int] | tuple[int, int] | None) -> bool:
    """Return True if local hour falls inside [start_hour, end_hour) (supports overnight wrap like [23, 8])."""
    if not quiet_hours or len(quiet_hours) != 2:
        return False
    try:
        start_h, end_h = int(quiet_hours[0]) % 24, int(quiet_hours[1]) % 24
    except (TypeError, ValueError):
        return False
    if start_h == end_h:
        return False
    hour = datetime.fromtimestamp(now_ts).hour
    if start_h < end_h:
        return start_h <= hour < end_h
    return hour >= start_h or hour < end_h


def check_tcp(port: int, host: str = "127.0.0.1", timeout: float = 1.2) -> tuple[bool, str]:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True, f":{port} ok"
    except OSError as exc:
        return False, f":{port} err({exc.errno or type(exc).__name__})"


def observe(previous, healthy, limit=2, quiet=False):
    """Reduce one observation to a state and an optional event."""
    if limit < 1:
        raise ValueError("The failure threshold must be positive.")
    notified = previous.get("notified", False)
    if healthy:
        return {"failures": 0, "notified": False}, "recovered" if notified else None
    failures = previous.get("failures", 0) + 1
    warn = failures >= limit and not notified and not quiet
    return {"failures": failures, "notified": notified or warn}, "down" if warn else None


def probe(check, repair=None, attempts=2):
    """A trusted caller may supply one explicit recovery operation."""
    if not 0 <= attempts <= 5:
        raise ValueError("Choose between zero and five attempts.")
    ok, detail = check()
    count = 0
    while not ok and repair and count < attempts:
        count += 1
        repair()
        ok, detail = check()
    return ok, detail, count


def save(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as out:
        json.dump(data, out)
    os.replace(out.name, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port", type=int)
    parser.add_argument("--state", type=Path, default=Path("guard-state.json"))
    parser.add_argument("--threshold", type=int, default=2)
    parser.add_argument("--quiet", type=int, nargs=2, choices=range(24), metavar=("START", "END"))
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or args.threshold < 1:
        parser.error("Choose a valid port and a positive threshold.")
    state = json.loads(args.state.read_text()) if args.state.exists() else {}
    key = str(args.port)
    ok, detail, _ = probe(lambda: check_tcp(args.port))
    record, event = observe(state.get(key, {}), ok, args.threshold,
                            is_quiet_hour(time.time(), args.quiet))
    state[key] = record
    save(args.state, state)
    print(json.dumps(dict(port=args.port, healthy=ok, event=event, **record)))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
