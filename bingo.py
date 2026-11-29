#!/usr/bin/env python3
"""Bingo game with a browser UI. Run: python3 bingo.py"""
import json
import random
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# MAX_PLAYERS = 8
PORT = 8000
LOCK = threading.Lock()


class Game:
    def __init__(self):
        self.new(1)

    def new(self, n, names=None):
        self.n = max(1, int(n))
        self.order = random.sample(range(1, 76), 75)  # ball call order
        self.pos = 0                                  # balls called so far
        self.cards = [self._make_card() for _ in range(self.n)]
        names = names or []
        self.names = [
            (names[i].strip() if i < len(names) and names[i].strip() else f"Player {i + 1}")
            for i in range(self.n)
        ]
        self.row_win = [None] * 5    # per row: {"player": i, "ball": b}
        self.corner_win = None
        self.game_win = None

    @staticmethod
    def _make_card():
        # Columns B, I, N, G, O: 5 unique numbers from each band
        cols = [random.sample(range(lo, lo + 15), 5) for lo in (1, 16, 31, 46, 61)]
        return [[cols[c][r] for c in range(5)] for r in range(5)]

    def called(self):
        return set(self.order[:self.pos])

    def next(self):
        if self.pos >= 75:
            return
        self.pos += 1
        self._check()

    def _check(self):
        called = self.called()
        ball = self.pos

        # Rows: first player to complete each row
        for r in range(5):
            if self.row_win[r] is None:
                for i, card in enumerate(self.cards):
                    if all(card[r][c] in called for c in range(5)):
                        self.row_win[r] = {"player": i, "ball": ball}
                        break

        corners = [(0, 0), (0, 4), (4, 0), (4, 4)]
        if self.corner_win is None:
            for i, card in enumerate(self.cards):
                if all(card[r][c] in called for r, c in corners):
                    self.corner_win = {"player": i, "ball": ball}
                    break

        if self.game_win is None:
            for i, card in enumerate(self.cards):
                if all(card[r][c] in called for r in range(5) for c in range(5)):
                    self.game_win = {"player": i, "ball": ball}
                    break

    def state(self):
        called = self.called()

        def win_info(w):
            if w is None:
                return {"winner": "", "ball": ""}
            return {"winner": self.names[w["player"]], "ball": w["ball"]}

        rows = [dict(label=f"Row {r + 1}", **win_info(self.row_win[r])) for r in range(5)]
        return {
            "n": self.n,
            "pos": self.pos,
            "ball": self.order[self.pos - 1] if self.pos else None,
            "done": self.pos >= 75,
            "called": sorted(called),
            "players": [
                {"name": self.names[i], "grid": self.cards[i]} for i in range(self.n)
            ],
            "winners": rows + [
                dict(label="Corners", **win_info(self.corner_win)),
                dict(label="Game", **win_info(self.game_win)),
            ],
        }


GAME = Game()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, obj):
        self._send(200, json.dumps(obj), "application/json")

    def do_GET(self):
        if self.path == "/":
            self._send(200, HTML, "text/html; charset=utf-8")
        elif self.path == "/state":
            with LOCK:
                self._send_json(GAME.state())
        else:
            self._send(404, "Not found", "text/plain")

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        with LOCK:
            if self.path == "/new":
                GAME.new(body.get("players", 1), body.get("names"))
            elif self.path == "/next":
                GAME.next()
            self._send_json(GAME.state())


HTML = """<!doctype html>
<html><head><meta charset="utf-8"><title>Bingo</title>
<style>
  body { font-family: -apple-system, Helvetica, Arial, sans-serif; background:#eef2f7; margin:0; padding:16px; color:#222; }
  h1 { margin:0 0 12px; font-size:22px; }
  .top { display:flex; gap:10px; align-items:center; flex-wrap:wrap; margin-bottom:14px; }
  button { padding:8px 14px; border:0; border-radius:6px; color:#fff; font-weight:600; cursor:pointer; }
  #new { background:#22a745; } #next { background:#c0392b; } #auto { background:#2c3e50; }
  button:disabled { opacity:.4; cursor:default; }
  input[type=number] { width:60px; padding:6px; }
  .main { display:flex; gap:20px; flex-wrap:wrap; align-items:flex-start; }
  .ball { background:#2c3e50; color:#fff; border-radius:10px; text-align:center; padding:10px 24px; }
  .ball .num { font-size:64px; font-weight:700; line-height:1.1; }
  .board { display:grid; grid-template-columns:repeat(15, 28px); gap:2px; }
  .board div { background:#fff; text-align:center; font-size:12px; padding:3px 0; border-radius:3px; }
  .board .on { background:#e74c3c; color:#fff; font-weight:700; }
  .cards { display:flex; flex-wrap:wrap; gap:14px; }
  .card { background:#fff; border:1px solid #bbb; border-radius:6px; padding:8px; }
  .card h3 { margin:0 0 6px; font-size:15px; color:#2c6fd6; }
  table { border-collapse:collapse; }
  th { font-size:12px; color:#555; padding:2px 6px; }
  td { width:34px; height:24px; text-align:center; font-size:14px; border:1px solid #ddd; }
  td.on { background:#e74c3c; color:#fff; font-weight:700; }
  .winners { background:#2c3e50; color:#fff; border-radius:6px; padding:10px; min-width:260px; }
  .winners table td, .winners table th { border:0; color:#fff; width:auto; padding:4px 10px; text-align:left; }
  .winners .w { color:#ffd54f; font-weight:700; }
  .status { margin-left:auto; font-weight:600; }
</style></head>
<body>
<h1>Bingo</h1>
<div class="top">
  <label>Players <input id="players" type="number" min="1" value="1"></label>
  <label>Names <input id="names" placeholder="Yuri, Annie, ..." size="32"></label>
  <button id="new">New game</button>
  <button id="next">Next</button>
  <button id="auto">Auto</button>
  <span class="status" id="status"></span>
</div>
<div class="main">
  <div>
    <div class="ball">
      <div>Ball</div>
      <div class="num" id="ballnum">-</div>
      <div id="pos"></div>
    </div>
    <div style="margin-top:14px;">
      <div class="board" id="board"></div>
    </div>
  </div>
  <div class="winners">
    <table id="winners"></table>
  </div>
  <div class="cards" id="cards" style="width:100%"></div>
</div>
<script>
let autoTimer = null;

async function post(path, body) {
  const r = await fetch(path, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(body || {})
  });
  return r.json();
}

function render(s) {
  const called = new Set(s.called);
  document.getElementById("ballnum").textContent = s.ball === null ? "-" : s.ball;
  document.getElementById("pos").textContent = s.pos + " of 75 called";
  document.getElementById("status").textContent = s.done ? "Game over (75 called)" : "";

  // Board: 1..75 in five columns of fifteen
  const board = document.getElementById("board");
  board.innerHTML = "";
  for (let n = 1; n <= 75; n++) {
    const d = document.createElement("div");
    d.textContent = n;
    if (called.has(n)) d.className = "on";
    board.appendChild(d);
  }

  // Winners
  const wt = document.getElementById("winners");
  wt.innerHTML = "<tr><th>Bingo!</th><th>Winner</th><th>Ball</th></tr>" +
    s.winners.map(w =>
      `<tr><td>${w.label}</td><td class="w">${w.winner}</td><td>${w.ball}</td></tr>`
    ).join("");

  // Cards
  const cards = document.getElementById("cards");
  cards.innerHTML = "";
  for (const p of s.players) {
    const div = document.createElement("div");
    div.className = "card";
    let html = `<h3>${p.name}</h3><table><tr><th>B</th><th>I</th><th>N</th><th>G</th><th>O</th></tr>`;
    for (const row of p.grid) {
      html += "<tr>" + row.map(v =>
        `<td class="${called.has(v) ? "on" : ""}">${v}</td>`
      ).join("") + "</tr>";
    }
    html += "</table>";
    div.innerHTML = html;
    cards.appendChild(div);
  }
}

async function refresh() {
  const r = await fetch("/state");
  render(await r.json());
}

function stopAuto() {
  if (autoTimer) { clearInterval(autoTimer); autoTimer = null; }
  document.getElementById("auto").textContent = "Auto";
}

document.getElementById("new").onclick = async () => {
  stopAuto();
  const players = Number(document.getElementById("players").value) || 1;
  const names = document.getElementById("names").value
    .split(",").map(s => s.trim());
  render(await post("/new", {players, names}));
};

document.getElementById("next").onclick = async () => {
  render(await post("/next"));
};

document.getElementById("auto").onclick = () => {
  if (autoTimer) { stopAuto(); return; }
  document.getElementById("auto").textContent = "Stop";
  autoTimer = setInterval(async () => {
    const s = await post("/next");
    render(s);
    if (s.done) stopAuto();
  }, 400);
};

refresh();
</script>
</body></html>
"""


def main():
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    url = f"http://127.0.0.1:{PORT}"
    print(f"Bingo running at {url} (Ctrl+C to stop)")
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()