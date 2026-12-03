"""Local-demo server owned by the macOS launcher; no shell or Terminal required."""
from __future__ import annotations

import argparse
import asyncio
import errno
import json
import os
from pathlib import Path
import signal
import socket
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def reserve_socket(port: int) -> socket.socket:
    """Reserve the port until Uvicorn takes over, avoiding a check/bind race."""
    if not 0 <= port <= 65535:
        raise ValueError("PORT must be between 0 and 65535.")
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        try:
            listener.bind(("127.0.0.1", port))
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE or port == 0:
                raise
            listener.bind(("127.0.0.1", 0))
        listener.listen(128)
        listener.setblocking(False)
        return listener
    except BaseException:
        listener.close()
        raise


def configure_local_demo(root: Path) -> int:
    """Load existing settings without editing .env or weakening cookie settings."""
    from dotenv import load_dotenv

    load_dotenv(root / ".env")
    if os.getenv("DEMO_MODE", "true").lower() not in {"true", "1", "yes"}:
        raise ValueError("The Mac launcher is for DEMO_MODE=true. Use the documented server setup for non-demo mode.")
    if os.getenv("COOKIE_SECURE", "false").lower() in {"true", "1", "yes"}:
        raise ValueError("COOKIE_SECURE=true requires HTTPS. Use the documented server setup, or a separate local demo configuration.")
    try:
        port = int(os.getenv("PORT", "8000"))
    except ValueError as exc:
        raise ValueError("PORT must be a number between 0 and 65535.") from exc
    if not 0 <= port <= 65535:
        raise ValueError("PORT must be between 0 and 65535.")
    return port


async def serve(listener: socket.socket, ready_file: Path) -> None:
    import uvicorn
    from backend.main import app

    port = listener.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port,
                                         access_log=False, timeout_graceful_shutdown=5))

    async def publish_readiness() -> None:
        while not server.started:
            await asyncio.sleep(0.05)
        # The parent made a private, unique directory for this launch.
        temporary = ready_file.with_suffix(".tmp")
        with temporary.open("x", encoding="utf-8") as stream:
            os.chmod(temporary, 0o600)
            json.dump({"pid": os.getpid(), "url": f"http://127.0.0.1:{port}"}, stream)
        temporary.replace(ready_file)

    publisher = asyncio.create_task(publish_readiness())
    # Uvicorn replays SIGTERM after graceful shutdown. Let that replay return so
    # this wrapper can remove its readiness file before the process exits.
    previous_term_handler = signal.signal(signal.SIGTERM, lambda *_: None)
    previous_break_handler = None
    if hasattr(signal, "SIGBREAK"):
        previous_break_handler = signal.signal(signal.SIGBREAK, lambda *_: setattr(server, "should_exit", True))
    try:
        await server.serve(sockets=[listener])
    finally:
        publisher.cancel()
        await asyncio.gather(publisher, return_exceptions=True)
        ready_file.unlink(missing_ok=True)
        signal.signal(signal.SIGTERM, previous_term_handler)
        if previous_break_handler is not None:
            signal.signal(signal.SIGBREAK, previous_break_handler)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ready-file", required=True, type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(PROJECT_ROOT))
    try:
        port = configure_local_demo(PROJECT_ROOT)
        with reserve_socket(port) as listener:
            port = listener.getsockname()[1]
            os.environ.update(HOST="127.0.0.1", PORT=str(port), DEBUG="false",
                              PUBLIC_BASE_URL=f"http://127.0.0.1:{port}")
            asyncio.run(serve(listener, args.ready_file))
        return 0
    except Exception as exc:
        print(f"HealthScout could not start: {exc}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
