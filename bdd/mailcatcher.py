"""A tiny SMTP catcher with an HTTP API, for the BDD suite.

The app sends email through its normal SMTP path (EMAIL_BACKEND smtp) to this
server; scenarios read the caught emails over HTTP, like a person reading
their inbox. Nothing is delivered anywhere.

    python bdd/mailcatcher.py --smtp-port 2525 --http-port 8025

HTTP API (JSON):

    GET    /messages   every caught email, oldest first:
                       [{"id", "received_at", "from", "to": [...], "subject", "body",
                         "headers": {name: value}}]
    DELETE /messages   forget all caught emails
    POST   /refuse     body {"to": address}: turn away the next email to that
                       address with a temporary error (451), like a mail
                       server that is briefly unavailable; DELETE /messages
                       also forgets these
    POST   /hold       body {"to": address}: keep the next email to that
                       address waiting before it is accepted, like a slow
                       mail server, until POST /release names the address
                       or HOLD_SECONDS have passed; DELETE /messages lets
                       a waiting email through and forgets the rest
    GET    /held       the addresses whose email is waiting right now
    POST   /release    body {"to": address}: accept the waiting email
    GET    /health     "ok"
"""

import argparse
import asyncio
import email
import email.policy
import json
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from aiosmtpd.controller import Controller

_lock = threading.Lock()
_messages: list[dict] = []
_next_id = 1
_refuse: set[str] = set()
_hold: set[str] = set()  # the next email to these addresses waits
_held: set[str] = set()  # an email to these addresses is waiting now
_released: set[str] = set()
# Below the app's EMAIL_TIMEOUT (15 s), so a hold never makes the send fail.
HOLD_SECONDS = 10
HOLD_POLL_SECONDS = 0.1


def _text_body(msg) -> str:
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    return part.get_content()


async def _wait_if_held(recipients: list[str]) -> None:
    with _lock:
        held = _hold.intersection(recipients)
        _hold.difference_update(held)
        _held.update(held)
    if not held:
        return
    deadline = time.monotonic() + HOLD_SECONDS
    while time.monotonic() < deadline:
        with _lock:
            if held <= _released:
                break
        await asyncio.sleep(HOLD_POLL_SECONDS)
    with _lock:
        _held.difference_update(held)
        _released.difference_update(held)


class Handler:
    async def handle_DATA(self, server, session, envelope):  # noqa: N802 (aiosmtpd API)
        global _next_id
        msg = email.message_from_bytes(envelope.original_content, policy=email.policy.default)
        await _wait_if_held([t.lower() for t in envelope.rcpt_tos])
        with _lock:
            refused = _refuse.intersection(t.lower() for t in envelope.rcpt_tos)
            if refused:
                _refuse.difference_update(refused)
                return "451 4.3.0 Temporarily refused (BDD mail catcher)"
            _messages.append(
                {
                    "id": _next_id,
                    "received_at": time.time(),
                    "from": envelope.mail_from,
                    "to": list(envelope.rcpt_tos),
                    "subject": str(msg.get("Subject", "")),
                    "body": _text_body(msg),
                    "headers": {k: str(v) for k, v in msg.items()},
                }
            )
            _next_id += 1
        return "250 Message accepted"


class Api(BaseHTTPRequestHandler):
    def _send(self, status: int, payload) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802 (http.server API)
        if self.path == "/health":
            self._send(HTTPStatus.OK, "ok")
        elif self.path == "/messages":
            with _lock:
                self._send(HTTPStatus.OK, list(_messages))
        elif self.path == "/held":
            with _lock:
                self._send(HTTPStatus.OK, sorted(_held))
        else:
            self._send(HTTPStatus.NOT_FOUND, {"error": "not found"})

    def do_DELETE(self):  # noqa: N802 (http.server API)
        if self.path == "/messages":
            with _lock:
                _messages.clear()
                _refuse.clear()
                _hold.clear()
                _released.update(_held)
            self._send(HTTPStatus.OK, {"deleted": True})
        else:
            self._send(HTTPStatus.NOT_FOUND, {"error": "not found"})

    def do_POST(self):  # noqa: N802 (http.server API)
        length = int(self.headers.get("Content-Length", "0"))
        address = json.loads(self.rfile.read(length) or b"{}").get("to", "").lower()
        if self.path == "/refuse":
            with _lock:
                _refuse.add(address)
            self._send(HTTPStatus.OK, {"refusing": address})
        elif self.path == "/hold":
            with _lock:
                _hold.add(address)
            self._send(HTTPStatus.OK, {"holding": address})
        elif self.path == "/release":
            with _lock:
                _released.add(address)
            self._send(HTTPStatus.OK, {"released": address})
        else:
            self._send(HTTPStatus.NOT_FOUND, {"error": "not found"})

    def log_message(self, *args):
        pass


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--smtp-port", type=int, required=True)
    parser.add_argument("--http-port", type=int, required=True)
    args = parser.parse_args()
    controller = Controller(Handler(), hostname=args.host, port=args.smtp_port)
    controller.start()
    httpd = ThreadingHTTPServer((args.host, args.http_port), Api)
    print(f"SMTP on {args.host}:{args.smtp_port}, API on http://{args.host}:{args.http_port}")
    try:
        httpd.serve_forever()
    finally:
        controller.stop()


if __name__ == "__main__":
    main()
