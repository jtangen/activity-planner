"""Launch the Activity Planner web app."""

import threading
import webbrowser

from actplan.server import app


def main():
    port = 5050
    url = f"http://localhost:{port}"
    threading.Timer(1.0, webbrowser.open, args=[url]).start()
    print(f"\n  Activity Planner running at {url}\n")
    app.run(host="127.0.0.1", port=port, debug=False)


if __name__ == "__main__":
    main()
