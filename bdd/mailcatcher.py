"""A tiny SMTP catcher with an HTTP API, for the BDD suite.

The app sends email through its normal SMTP path (EMAIL_BACKEND smtp) to this
server; scenarios read the caught emails over HTTP, like a person reading
their inbox. Nothing is delivered anywhere.

    python bdd/mailcatcher.py --smtp-port 2525 --http-port 8025

HTTP API (JSON):

    GET    /messages   every caught email, oldest first:
                       [{"id", "received_at", "from", "to": [...], "subject", "body"}]
    DELETE /messages   forget all caught emails
    GET    /health     "ok"
"""

import argparse
import email
import email.policy
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from aiosmtpd.controller import Controller

_lock = threading.Lock()
_messages: list[dict] = []
_next_id = 1


def _text_body(msg) -> str:
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    return part.get_content()


class Handler:
    async def handle_DATA(self, server, session, envelope):  # noqa: N802 (aiosmtpd API)
        global _next_id
        msg = email.message_from_bytes(envelope.original_content, policy=email.policy.default)
        with _lock:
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
            self._send(200, "ok")
        elif self.path == "/messages":
            with _lock:
                self._send(200, list(_messages))
        else:
            self._send(404, {"error": "not found"})

    def do_DELETE(self):  # noqa: N802 (http.server API)
        if self.path == "/messages":
            with _lock:
                _messages.clear()
            self._send(200, {"deleted": True})
        else:
            self._send(404, {"error": "not found"})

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
