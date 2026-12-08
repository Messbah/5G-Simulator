"""Start the 5G Simulator web app.

    python serve.py                 # http://127.0.0.1:8000
    python serve.py --port 9000 --open

Binds to localhost only by default. Use --host 0.0.0.0 only on a network you
trust: the app has no login, and every request runs CPU-heavy simulations.
"""
import argparse
import threading
import webbrowser

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description="5G Simulator web app")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--open", action="store_true", help="open the browser when ready")
    args = parser.parse_args()

    url = f"http://{'127.0.0.1' if args.host in ('0.0.0.0', '::') else args.host}:{args.port}/"
    print(f"5G Simulator running at {url}  (Ctrl+C to stop)")
    if args.open:
        threading.Timer(1.2, webbrowser.open, args=(url,)).start()
    uvicorn.run("webapp.app:app", host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
