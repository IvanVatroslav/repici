"""Ask the app's reset helper (`manage.py reset_data --listen`, started by
bdd/run.py) to empty the site, and wait until it has."""

import socket

# A reset waits up to 30 s for a running background job (reset_data.py).
TIMEOUT_SECONDS = 60


class ResetFailed(Exception):
    """The data was not reset: the run must stop, not go on with old data."""


def reset(address: str) -> str:
    """Reset through the helper at ``host:port``; return its answer."""
    host, port = address.rsplit(":", 1)
    try:
        with (
            socket.create_connection((host, int(port)), timeout=TIMEOUT_SECONDS) as conn,
            conn.makefile("rwb") as stream,
        ):
            stream.write(b"reset\n")
            stream.flush()
            answer = stream.readline().decode().strip()
    except OSError as exc:
        raise ResetFailed(
            f"The reset helper at {address} did not answer ({exc}). It stops after a failed "
            "reset; its log is reset-helper.log in the run's logs folder."
        ) from exc
    if not answer.startswith("ok"):
        raise ResetFailed(
            f"The reset helper at {address} did not reset the data: {answer or 'no answer'}"
        )
    return answer
