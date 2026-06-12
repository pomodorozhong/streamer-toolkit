import json
import queue
import sys
import threading
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.config import CHAT_WEB_HOST, CHAT_WEB_MAX_HISTORY, CHAT_WEB_PORT
from app.messaging.rabbitmq import connect_blocking, consume_json, setup_subscriber_channel
from app.messaging.schemas import ChatMessage
from app.messaging.topology import Exchanges, Queues
from app.processes.registry import register_subscriber

INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Twitch Chat</title>
  <style>
    :root {
      color-scheme: dark;
      --bg: #0e0e10;
      --panel: #18181b;
      --border: #2f2f35;
      --text: #efeff1;
      --muted: #adadb8;
      --accent: #9147ff;
      --username: #bf94ff;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      background: radial-gradient(circle at top, #1f1235 0%, var(--bg) 45%);
      color: var(--text);
      font-family: Inter, system-ui, -apple-system, sans-serif;
    }
    .shell {
      max-width: 720px;
      margin: 0 auto;
      padding: 24px 16px 32px;
    }
    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 16px;
    }
    h1 {
      margin: 0;
      font-size: 1.25rem;
      font-weight: 600;
    }
    .status {
      font-size: 0.85rem;
      color: var(--muted);
    }
    .status.live { color: #00d26a; }
    .chat-box {
      height: min(70vh, 640px);
      overflow-y: auto;
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 8px;
      box-shadow: 0 12px 40px rgba(0, 0, 0, 0.35);
    }
    .message {
      line-height: 1.45;
      word-break: break-word;
      animation: fade-in 0.2s ease;
    }
    @keyframes fade-in {
      from { opacity: 0; transform: translateY(4px); }
      to { opacity: 1; transform: translateY(0); }
    }
    .timestamp {
      color: var(--muted);
      font-size: 0.8rem;
      margin-right: 8px;
    }
    .username {
      color: var(--username);
      font-weight: 600;
      margin-right: 6px;
    }
    .empty {
      color: var(--muted);
      margin: auto;
      text-align: center;
    }
  </style>
</head>
<body>
  <div class="shell">
    <header>
      <h1>Live Chat</h1>
      <div id="status" class="status">Connecting...</div>
    </header>
    <div id="chat" class="chat-box">
      <div class="empty">Waiting for messages...</div>
    </div>
  </div>
  <script>
    const chatEl = document.getElementById("chat");
    const statusEl = document.getElementById("status");
    let autoScroll = true;

    chatEl.addEventListener("scroll", () => {
      const distanceFromBottom = chatEl.scrollHeight - chatEl.scrollTop - chatEl.clientHeight;
      autoScroll = distanceFromBottom < 48;
    });

    function formatTime(iso) {
      const date = new Date(iso);
      return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    }

    function appendMessage(message) {
      const empty = chatEl.querySelector(".empty");
      if (empty) empty.remove();

      const row = document.createElement("div");
      row.className = "message";
      row.innerHTML =
        `<span class="timestamp">${formatTime(message.timestamp)}</span>` +
        `<span class="username">${escapeHtml(message.username)}</span>` +
        `<span class="text">${escapeHtml(message.message)}</span>`;
      chatEl.appendChild(row);

      if (autoScroll) {
        chatEl.scrollTop = chatEl.scrollHeight;
      }
    }

    function escapeHtml(value) {
      return value
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;");
    }

    async function loadHistory() {
      const response = await fetch("/api/history");
      const messages = await response.json();
      messages.forEach(appendMessage);
    }

    function connectStream() {
      const source = new EventSource("/api/events");
      source.onopen = () => {
        statusEl.textContent = "Live";
        statusEl.classList.add("live");
      };
      source.onmessage = (event) => {
        appendMessage(JSON.parse(event.data));
      };
      source.onerror = () => {
        statusEl.textContent = "Reconnecting...";
        statusEl.classList.remove("live");
      };
    }

    loadHistory().then(connectStream);
  </script>
</body>
</html>
"""


class ChatHub:
    def __init__(self, max_history: int) -> None:
        self._max_history = max_history
        self._lock = threading.Lock()
        self._history: list[ChatMessage] = []
        self._listeners: list[queue.Queue[ChatMessage]] = []

    def add_message(self, message: ChatMessage) -> None:
        with self._lock:
            self._history.append(message)
            if len(self._history) > self._max_history:
                self._history = self._history[-self._max_history :]

            for listener in self._listeners:
                try:
                    listener.put_nowait(message)
                except queue.Full:
                    pass

    def get_history(self) -> list[ChatMessage]:
        with self._lock:
            return list(self._history)

    def listen(self) -> queue.Queue[ChatMessage]:
        listener: queue.Queue[ChatMessage] = queue.Queue(maxsize=100)
        with self._lock:
            self._listeners.append(listener)
        return listener

    def remove_listener(self, listener: queue.Queue[ChatMessage]) -> None:
        with self._lock:
            if listener in self._listeners:
                self._listeners.remove(listener)


def make_handler(chat_hub: ChatHub) -> type[BaseHTTPRequestHandler]:
    class ChatWebHandler(BaseHTTPRequestHandler):
        hub: ChatHub = chat_hub

        def log_message(self, format: str, *args: object) -> None:
            return

        def do_GET(self) -> None:
            if self.path == "/":
                self._respond_html(INDEX_HTML)
                return
            if self.path == "/api/history":
                payload = [asdict(message) for message in self.hub.get_history()]
                self._respond_json(payload)
                return
            if self.path == "/api/events":
                self._respond_events()
                return
            self.send_error(HTTPStatus.NOT_FOUND)

        def _respond_html(self, html: str) -> None:
            body = html.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _respond_json(self, payload: object) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _respond_events(self) -> None:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.end_headers()

            listener = self.hub.listen()
            try:
                while True:
                    try:
                        message = listener.get(timeout=15)
                    except queue.Empty:
                        self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
                        continue
                    data = json.dumps(asdict(message)).encode("utf-8")
                    self.wfile.write(b"data: ")
                    self.wfile.write(data)
                    self.wfile.write(b"\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                self.hub.remove_listener(listener)

    return ChatWebHandler


def _consume_messages(hub: ChatHub) -> None:
    connection = connect_blocking()
    channel = connection.channel()
    setup_subscriber_channel(channel, Exchanges.TWITCH_CHAT, Queues.TWITCH_CHAT_WEB)

    def handle_message(body: bytes) -> None:
        hub.add_message(ChatMessage.from_json(body))

    try:
        consume_json(channel, Queues.TWITCH_CHAT_WEB, handle_message)
    finally:
        if connection.is_open:
            connection.close()


@register_subscriber(
    name="sub2",
    exchange=Exchanges.TWITCH_CHAT,
    queue=Queues.TWITCH_CHAT_WEB,
    description="RabbitMQ chat messages → live web UI",
)
def main() -> None:
    hub = ChatHub(max_history=CHAT_WEB_MAX_HISTORY)
    consumer = threading.Thread(target=_consume_messages, args=(hub,), daemon=True)
    consumer.start()

    handler = make_handler(hub)
    server = ThreadingHTTPServer((CHAT_WEB_HOST, CHAT_WEB_PORT), handler)
    print(
        f"Serving live chat at http://{CHAT_WEB_HOST}:{CHAT_WEB_PORT}/",
        file=sys.stderr,
    )

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Shutting down sub2...", file=sys.stderr)
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
