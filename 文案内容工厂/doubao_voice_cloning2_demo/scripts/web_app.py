from __future__ import annotations

import json
import mimetypes
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from tts_client import TTSClientError, synthesize_to_wav


BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "web"
OUT_DIR = BASE_DIR / "out"
IN_DIR = BASE_DIR / "in"


class AppHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_file(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            self.send_error(404, "Not Found")
            return
        ctype, _ = mimetypes.guess_type(str(path))
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if path in ("/", "/index.html"):
            self._send_file(WEB_DIR / "index.html")
            return
        if path == "/app.js":
            self._send_file(WEB_DIR / "app.js")
            return
        if path == "/styles.css":
            self._send_file(WEB_DIR / "styles.css")
            return
        if path == "/api/files":
            items = []
            for p in sorted(OUT_DIR.glob("*.wav"), key=lambda x: x.stat().st_mtime, reverse=True):
                items.append(
                    {
                        "name": p.name,
                        "size": p.stat().st_size,
                        "url": f"/audio/{p.name}",
                    }
                )
            self._send_json(200, {"files": items})
            return
        if path.startswith("/audio/"):
            filename = path.removeprefix("/audio/")
            self._send_file(OUT_DIR / filename)
            return
        if path == "/api/input-files":
            items = []
            for p in sorted(IN_DIR.glob("*")):
                if p.is_file() and p.suffix.lower() in {".txt", ".md"}:
                    items.append({"name": p.name, "stem": p.stem})
            self._send_json(200, {"files": items})
            return
        self.send_error(404, "Not Found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/synthesize":
            payload = self._read_json()
            text = str(payload.get("text", "")).strip()
            filename = str(payload.get("filename", "")).strip()
            if not text:
                self._send_json(400, {"error": "text 不能为空"})
                return
            if not filename:
                self._send_json(400, {"error": "filename 不能为空"})
                return
            safe_name = "".join(ch for ch in filename if ch not in '\\/:*?"<>|').strip()
            if not safe_name:
                self._send_json(400, {"error": "filename 无效"})
                return
            if not safe_name.endswith(".wav"):
                safe_name += ".wav"
            out_path = OUT_DIR / safe_name
            try:
                result = synthesize_to_wav(text=text, output_path=out_path)
            except TTSClientError as exc:
                self._send_json(400, {"error": str(exc)})
                return
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
                return
            self._send_json(
                200,
                {
                    "ok": True,
                    "file": {
                        "name": out_path.name,
                        "url": f"/audio/{out_path.name}",
                    },
                    "usage": result.get("usage"),
                    "log_id": result.get("log_id"),
                },
            )
            return

        if parsed.path == "/api/synthesize-from-input":
            payload = self._read_json()
            input_name = str(payload.get("input_name", "")).strip()
            if not input_name:
                self._send_json(400, {"error": "input_name 不能为空"})
                return
            src = IN_DIR / input_name
            if not src.exists():
                self._send_json(404, {"error": "输入文件不存在"})
                return
            text = src.read_text(encoding="utf-8").strip()
            if not text:
                self._send_json(400, {"error": "输入文件为空"})
                return
            out_path = OUT_DIR / f"{src.stem}.wav"
            try:
                result = synthesize_to_wav(text=text, output_path=out_path)
            except TTSClientError as exc:
                self._send_json(400, {"error": str(exc)})
                return
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
                return
            self._send_json(
                200,
                {
                    "ok": True,
                    "file": {
                        "name": out_path.name,
                        "url": f"/audio/{out_path.name}",
                    },
                    "usage": result.get("usage"),
                    "log_id": result.get("log_id"),
                },
            )
            return

        self.send_error(404, "Not Found")


def main() -> int:
    port = 8787
    if len(sys.argv) > 1:
        port = int(sys.argv[1])
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", port), AppHandler)
    print(f"[INFO] Web UI running at http://127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
