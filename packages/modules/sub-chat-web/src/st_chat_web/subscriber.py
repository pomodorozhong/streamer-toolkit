import json
import queue
import sys
import threading
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from st_chat_web.config import ChatWebConfig
from streamer_toolkit.messaging.rabbitmq import connect_blocking, consume_json, setup_subscriber_channel
from streamer_toolkit.messaging.schemas import ChatMessage
from streamer_toolkit.messaging.topology import Exchanges, Queues
from streamer_toolkit.processes.registry import register_subscriber
from streamer_toolkit.sdk.config_store import get_config_store

MODULE_ID = "sub_chat_web"


def build_index_html(cfg: ChatWebConfig) -> str:
    show_timestamps = "true" if cfg.show_timestamps else "false"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Twitch Chat</title>
  <style>
    :root {{
      color-scheme: dark;
      --bg: {cfg.background_color};
      --panel: {cfg.panel_color};
      --border: #2f2f35;
      --text: #efeff1;
      --muted: #adadb8;
      --accent: {cfg.accent_color};
      --username: {cfg.username_color};
      --font-scale: {cfg.font_scale};
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      background: radial-gradient(circle at top, #1f1235 0%, var(--bg) 45%);
      color: var(--text);
      font-family: Inter, system-ui, -apple-system, sans-serif;
      font-size: calc(16px * var(--font-scale));
    }}
    .shell {{
      max-width: 720px;
      margin: 0 auto;
      padding: 24px 16px 32px;
    }}
    header {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 16px;
    }}
    h1 {{ margin: 0; font-size: 1.25rem; font-weight: 600; }}
    .status {{ font-size: 0.85rem; color: var(--muted); }}
    .status.live {{ color: #00d26a; }}
    .chat-box {{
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
    }}
    .message {{ line-height: 1.45; word-break: break-word; }}
    .timestamp {{ color: var(--muted); font-size: 0.8rem; margin-right: 8px; }}
    .username {{ color: var(--username); font-weight: 600; margin-right: 6px; }}
    .empty {{ color: var(--muted); margin: auto; text-align: center; }}
  </style>
</head>
<body>
  <div class="shell">
    <header>
      <h1>{cfg.page_title}</h1>
      <div id="status" class="status">Connecting...</div>
    </header>
    <div id="chat" class="chat-box">
      <div class="empty">{cfg.empty_state_text}</div>
    </div>
  </div>
  <script>
    const chatEl = document.getElementById("chat");
    const statusEl = document.getElementById("status");
    let autoScroll = true;
    chatEl.addEventListener("scroll", () => {{
      const d = chatEl.scrollHeight - chatEl.scrollTop - chatEl.clientHeight;
      autoScroll = d < 48;
    }});
    function formatTime(iso) {{
      return new Date(iso).toLocaleTimeString([], {{ hour: "2-digit", minute: "2-digit", second: "2-digit" }});
    }}
    function escapeHtml(v) {{
      return v.replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
    }}
    function appendMessage(message) {{
      const empty = chatEl.querySelector(".empty");
      if (empty) empty.remove();
      const row = document.createElement("div");
      row.className = "message";
      const timestamp = {show_timestamps}
        ? `<span class="timestamp">${{formatTime(message.timestamp)}}</span>`
        : "";
      row.innerHTML =
        timestamp +
        `<span class="username">${{escapeHtml(message.username)}}</span>` +
        `<span class="text">${{escapeHtml(message.message)}}</span>`;
      chatEl.appendChild(row);
      if (autoScroll) chatEl.scrollTop = chatEl.scrollHeight;
    }}
    async function loadHistory() {{
      const response = await fetch("/api/history");
      (await response.json()).forEach(appendMessage);
    }}
    function connectStream() {{
      const source = new EventSource("/api/events");
      source.onopen = () => {{ statusEl.textContent = "Live"; statusEl.classList.add("live"); }};
      source.onmessage = (event) => appendMessage(JSON.parse(event.data));
      source.onerror = () => {{ statusEl.textContent = "Reconnecting..."; statusEl.classList.remove("live"); }};
    }}
    loadHistory().then(connectStream);
  </script>
</body>
</html>"""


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


def make_handler(chat_hub: ChatHub, cfg: ChatWebConfig) -> type[BaseHTTPRequestHandler]:
    index_html = build_index_html(cfg)

    class ChatWebHandler(BaseHTTPRequestHandler):
        hub: ChatHub = chat_hub

        def log_message(self, format: str, *args: object) -> None:
            return

        def do_GET(self) -> None:
            if self.path == "/":
                self._respond_html(index_html)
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
    module_id=MODULE_ID,
    exchange=Exchanges.TWITCH_CHAT,
    queue=Queues.TWITCH_CHAT_WEB,
    description="RabbitMQ chat messages → live web UI",
    config_schema=ChatWebConfig,
)
def main() -> None:
    cfg = get_config_store().get_typed(MODULE_ID, ChatWebConfig)
    hub = ChatHub(max_history=cfg.max_history)
    consumer = threading.Thread(target=_consume_messages, args=(hub,), daemon=True)
    consumer.start()

    handler = make_handler(hub, cfg)
    server = ThreadingHTTPServer((cfg.host, cfg.port), handler)
    print(f"Serving live chat at http://{cfg.host}:{cfg.port}/", file=sys.stderr)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print(f"Shutting down {MODULE_ID}...", file=sys.stderr)
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
