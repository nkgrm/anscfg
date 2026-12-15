import os
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

DB_HOST = os.environ.get("DB_HOST", "node-01.kp.local")
DB_PORT = os.environ.get("DB_PORT", "5432")
DB_NAME = os.environ.get("DB_NAME", "appdb")
DB_USER = os.environ.get("DB_USER", "appuser")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "AppPass123")
HOST_NAME = os.uname().nodename


def run_psql(sql: str) -> tuple[int, str]:
    env = os.environ.copy()
    env["PGPASSWORD"] = DB_PASSWORD
    cmd = [
        "psql",
        "-h", DB_HOST,
        "-p", DB_PORT,
        "-U", DB_USER,
        "-d", DB_NAME,
        "-t", "-A",
        "-c", sql,
    ]
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True)
    output = proc.stdout if proc.returncode == 0 else proc.stderr
    return proc.returncode, output.strip()


def fetch_notes() -> list[str]:
    code, out = run_psql("SELECT id || ': ' || content FROM notes ORDER BY id;")
    if code != 0 or not out:
        return []
    return out.splitlines()


class Handler(BaseHTTPRequestHandler):
    def _send_html(self, body: str, status: int = 200):
        encoded = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self):
        notes = fetch_notes()
        items_html = "".join(f"<li>{item}</li>" for item in notes) or "<li>Записей пока нет</li>"
        html = f"""<!doctype html>
<html lang="ru">
<head><meta charset="utf-8"><title>Сервис заметок</title></head>
<body>
  <h2>Узел приложения: {HOST_NAME}</h2>
  <p>База данных: {DB_USER}@{DB_HOST}:{DB_PORT}/{DB_NAME}</p>
  <form method="post" action="/add">
    <input type="text" name="content" placeholder="Текст записи" required />
    <button type="submit">Отправить в БД</button>
  </form>
  <h3>Записи в базе данных</h3>
  <ul>{items_html}</ul>
</body>
</html>"""
        self._send_html(html)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        data = parse_qs(raw)
        message = ""

        if self.path == "/add":
            content = data.get("content", [""])[0].strip()
            if content:
                safe_content = content.replace("'", "''")
                code, err = run_psql(f"INSERT INTO notes (content) VALUES ('{safe_content}');")
                message = "Запись добавлена в БД" if code == 0 else f"Ошибка вставки: {err}"

        notes = fetch_notes()
        items_html = "".join(f"<li>{item}</li>" for item in notes) or "<li>Записей пока нет</li>"
        html = f"""<!doctype html>
<html lang="ru">
<head><meta charset="utf-8"><title>Результат</title></head>
<body>
  <h2>Узел приложения: {HOST_NAME}</h2>
  <p><strong>Статус:</strong> {message}</p>
  <p><a href="/">Вернуться к списку</a></p>
  <h3>Записи в базе данных</h3>
  <ul>{items_html}</ul>
</body>
</html>"""
        self._send_html(html)


if __name__ == "__main__":
    run_psql("CREATE TABLE IF NOT EXISTS notes (id SERIAL PRIMARY KEY, content TEXT NOT NULL);")
    server = ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("APP_PORT", "8080"))), Handler)
    server.serve_forever()
