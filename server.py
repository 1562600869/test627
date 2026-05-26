#!/usr/bin/env python3
import sqlite3
import json
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

DB_NAME = 'diet.db'
VALID_SEVERITIES = {'注意', '避免', '绝对禁止'}

def escape_like(s):
    return s.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS forbidden_food
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT NOT NULL,
                  reason TEXT,
                  severity TEXT NOT NULL,
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    conn.commit()
    conn.close()

class Handler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def send_html(self):
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        with open('index.html', 'r', encoding='utf-8') as f:
            self.wfile.write(f.read().encode('utf-8'))

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == '/' or parsed.path == '/index.html':
            self.send_html()
        elif parsed.path == '/api/list':
            conn = sqlite3.connect(DB_NAME)
            conn.row_factory = sqlite3.Row
            c = conn.cursor()
            c.execute('SELECT * FROM forbidden_food ORDER BY created_at DESC')
            rows = [dict(row) for row in c.fetchall()]
            conn.close()
            self.send_json(rows)
        elif parsed.path == '/api/search':
            query = parse_qs(parsed.query).get('q', [''])[0]
            escaped = escape_like(query)
            conn = sqlite3.connect(DB_NAME)
            conn.row_factory = sqlite3.Row
            c = conn.cursor()
            c.execute('SELECT * FROM forbidden_food WHERE name LIKE ? ESCAPE \'\\\'', (f'%{escaped}%',))
            rows = [dict(row) for row in c.fetchall()]
            conn.close()
            self.send_json(rows)
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == '/api/add':
            length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(length).decode('utf-8')
            data = parse_qs(body)
            name = data.get('name', [''])[0].strip()
            reason = data.get('reason', [''])[0].strip()
            severity = data.get('severity', ['注意'])[0]
            if severity not in VALID_SEVERITIES:
                self.send_json({'success': False, 'error': '严重程度不合法'}, 400)
                return
            if name:
                conn = sqlite3.connect(DB_NAME)
                c = conn.cursor()
                c.execute('INSERT INTO forbidden_food (name, reason, severity) VALUES (?, ?, ?)',
                          (name, reason, severity))
                conn.commit()
                last_id = c.lastrowid
                conn.close()
                self.send_json({'id': last_id, 'success': True})
            else:
                self.send_json({'success': False, 'error': '名称不能为空'}, 400)
        else:
            self.send_response(404)
            self.end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

if __name__ == '__main__':
    init_db()
    port = 8080
    server = HTTPServer(('localhost', port), Handler)
    print(f"服务器启动在 http://localhost:{port}")
    server.serve_forever()
