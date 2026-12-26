# Health Guard

Check one local TCP service and emit an event when its state changes. Designed for a scheduler that calls the command once per interval. Python 3.11+ and the standard library are enough.

    python3 guard.py 8080 --threshold 2 --quiet 23 8
    python3 -m unittest -v

Use the port of your own local service. Each invocation prints a JSON record. An open socket returns exit code 0. A failed check returns 1, even when notifications are muted.

Two consecutive failures emit one **down** event. Further failures stay silent until recovery. Quiet hours use the machine's local time and defer the first alert until the next failing check outside the window. A **recovered** event follows a previously reported outage.

The default state file is guard-state.json. Use a dedicated state file and a single writer. The command only checks loopback and never starts or stops a service. Python callers can pass a trusted repair callback to probe, which rechecks after each attempt and stops after success or the configured limit.
