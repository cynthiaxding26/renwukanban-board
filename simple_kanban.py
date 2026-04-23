from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from flask import Flask, redirect, render_template_string, request, url_for

app = Flask(__name__)
DB_FILE = Path(__file__).with_name("kanban.db")
COLUMNS = ["Todo", "Doing", "Done"]
PRIORITIES = ["低", "中", "高", "紧急"]
PRIORITY_COLORS = {
    "低": "#94a3b8",
    "中": "#3b82f6",
    "高": "#f59e0b",
    "紧急": "#ef4444",
}

HTML = """
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>团队本地看板</title>
  <style>
    :root {
      --bg: #eef2ff;
      --panel: rgba(255,255,255,0.85);
      --card: #ffffff;
      --line: #dbe4ff;
      --text: #1f2937;
      --muted: #6b7280;
      --brand: #4f46e5;
      --brand-2: #7c3aed;
      --danger: #ef4444;
      --shadow: 0 18px 40px rgba(79, 70, 229, 0.12);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
      background: radial-gradient(circle at top left, #dbeafe 0%, #eef2ff 38%, #f8fafc 100%);
      color: var(--text);
    }
    .wrap { max-width: 1320px; margin: 0 auto; padding: 32px 20px 48px; }
    .hero {
      display: flex;
      justify-content: space-between;
      align-items: end;
      gap: 20px;
      margin-bottom: 24px;
    }
    .hero h1 { margin: 0 0 10px; font-size: 34px; }
    .hero p { margin: 0; color: var(--muted); }
    .badge {
      background: rgba(79, 70, 229, 0.1);
      color: var(--brand);
      border: 1px solid rgba(79, 70, 229, 0.15);
      padding: 10px 14px;
      border-radius: 999px;
      font-size: 14px;
      white-space: nowrap;
    }
    .composer {
      background: var(--panel);
      backdrop-filter: blur(10px);
      border: 1px solid rgba(255,255,255,0.6);
      box-shadow: var(--shadow);
      border-radius: 22px;
      padding: 20px;
      margin-bottom: 24px;
    }
    .composer-grid {
      display: grid;
      grid-template-columns: 2fr 1fr 1fr 1fr auto;
      gap: 12px;
      align-items: end;
    }
    .field { display: flex; flex-direction: column; gap: 8px; }
    .field label { font-size: 13px; color: var(--muted); }
    input, select, button {
      width: 100%;
      border-radius: 14px;
      border: 1px solid var(--line);
      padding: 12px 14px;
      font-size: 14px;
      background: #fff;
      color: var(--text);
    }
    input:focus, select:focus {
      outline: none;
      border-color: #818cf8;
      box-shadow: 0 0 0 4px rgba(129,140,248,0.16);
    }
    button {
      cursor: pointer;
      background: linear-gradient(135deg, var(--brand), var(--brand-2));
      color: white;
      border: none;
      font-weight: 600;
      box-shadow: 0 10px 20px rgba(79, 70, 229, 0.25);
    }
    button.secondary {
      background: white;
      color: var(--text);
      border: 1px solid var(--line);
      box-shadow: none;
    }
    button.danger {
      background: #fff5f5;
      color: var(--danger);
      border: 1px solid #fecaca;
      box-shadow: none;
    }
    .board {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 18px;
      align-items: start;
    }
    .column {
      background: rgba(255,255,255,0.8);
      border: 1px solid rgba(255,255,255,0.8);
      border-radius: 24px;
      padding: 16px;
      box-shadow: var(--shadow);
      min-height: 500px;
    }
    .column-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 14px;
    }
    .column-header h2 { margin: 0; font-size: 20px; }
    .count {
      min-width: 30px;
      height: 30px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      padding: 0 10px;
      border-radius: 999px;
      background: #eef2ff;
      color: var(--brand);
      font-size: 13px;
      font-weight: 700;
    }
    .card {
      background: var(--card);
      border: 1px solid #edf2ff;
      border-radius: 18px;
      padding: 16px;
      margin-bottom: 14px;
      box-shadow: 0 8px 20px rgba(15, 23, 42, 0.05);
    }
    .card:last-child { margin-bottom: 0; }
    .card-top {
      display: flex;
      justify-content: space-between;
      gap: 12px;
      align-items: start;
      margin-bottom: 12px;
    }
    .card-title {
      margin: 0;
      font-size: 17px;
      line-height: 1.4;
      word-break: break-word;
    }
    .priority {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      border-radius: 999px;
      padding: 6px 10px;
      color: white;
      font-size: 12px;
      font-weight: 700;
      white-space: nowrap;
    }
    .meta {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
      margin-bottom: 14px;
    }
    .meta-item {
      background: #f8fafc;
      border-radius: 14px;
      padding: 10px 12px;
    }
    .meta-label {
      display: block;
      font-size: 12px;
      color: var(--muted);
      margin-bottom: 4px;
    }
    .meta-value {
      font-size: 14px;
      font-weight: 600;
      word-break: break-word;
    }
    .muted { color: var(--muted); }
    .card-actions {
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 10px;
      align-items: center;
    }
    .inline { margin: 0; }
    .empty {
      text-align: center;
      color: var(--muted);
      padding: 30px 12px;
      border: 1px dashed #cbd5e1;
      border-radius: 18px;
      background: rgba(248,250,252,0.7);
    }
    @media (max-width: 1024px) {
      .composer-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .board { grid-template-columns: 1fr; }
    }
    @media (max-width: 640px) {
      .hero { flex-direction: column; align-items: start; }
      .composer-grid, .meta, .card-actions { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="hero">
      <div>
        <h1>团队本地看板</h1>
        <p>适合局域网或本机多人共享使用，任务保存在 SQLite 数据库里，更稳一点。</p>
      </div>
      <div class="badge">数据库文件: kanban.db</div>
    </div>

    <form method="post" action="{{ url_for('add_task') }}" class="composer">
      <div class="composer-grid">
        <div class="field">
          <label for="title">任务内容</label>
          <input id="title" name="title" placeholder="例如：完成登录页联调" required>
        </div>
        <div class="field">
          <label for="assignee">负责人</label>
          <input id="assignee" name="assignee" placeholder="例如：小王 / Alice">
        </div>
        <div class="field">
          <label for="due_date">截止日期</label>
          <input id="due_date" name="due_date" type="date">
        </div>
        <div class="field">
          <label for="priority">优先级</label>
          <select id="priority" name="priority">
            {% for level in priorities %}
            <option value="{{ level }}" {% if level == '中' %}selected{% endif %}>{{ level }}</option>
            {% endfor %}
          </select>
        </div>
        <div class="field">
          <label>&nbsp;</label>
          <button type="submit">新增任务</button>
        </div>
      </div>
    </form>

    <div class="board">
      {% for column in columns %}
      <section class="column">
        <div class="column-header">
          <h2>{{ column }}</h2>
          <span class="count">{{ tasks[column]|length }}</span>
        </div>

        {% for task in tasks[column] %}
        <article class="card">
          <div class="card-top">
            <h3 class="card-title">{{ task['title'] }}</h3>
            <span class="priority" style="background: {{ priority_colors.get(task['priority'], '#64748b') }};">{{ task['priority'] }}</span>
          </div>

          <div class="meta">
            <div class="meta-item">
              <span class="meta-label">负责人</span>
              <span class="meta-value">{{ task['assignee'] or '未分配' }}</span>
            </div>
            <div class="meta-item">
              <span class="meta-label">截止日期</span>
              <span class="meta-value">{{ task['due_date'] or '未设置' }}</span>
            </div>
          </div>

          <div class="card-actions">
            <form method="post" action="{{ url_for('update_task', task_id=task['id']) }}" class="inline">
              <select name="status" onchange="this.form.submit()">
                {% for option in columns %}
                <option value="{{ option }}" {% if option == task['status'] %}selected{% endif %}>{{ option }}</option>
                {% endfor %}
              </select>
            </form>
            <form method="post" action="{{ url_for('delete_task', task_id=task['id']) }}" class="inline" onsubmit="return confirm('确认删除这个任务？')">
              <button type="submit" class="danger">删除</button>
            </form>
          </div>

          <form method="post" action="{{ url_for('update_task', task_id=task['id']) }}" style="margin-top: 10px; display: grid; gap: 10px;">
            <input type="hidden" name="status" value="{{ task['status'] }}">
            <input name="title" value="{{ task['title'] }}" placeholder="任务内容" required>
            <div class="meta">
              <div class="field" style="gap: 6px;">
                <label>负责人</label>
                <input name="assignee" value="{{ task['assignee'] }}" placeholder="负责人">
              </div>
              <div class="field" style="gap: 6px;">
                <label>截止日期</label>
                <input name="due_date" type="date" value="{{ task['due_date'] }}">
              </div>
            </div>
            <div class="card-actions">
              <select name="priority">
                {% for level in priorities %}
                <option value="{{ level }}" {% if level == task['priority'] %}selected{% endif %}>{{ level }}</option>
                {% endfor %}
              </select>
              <button type="submit" class="secondary">保存</button>
            </div>
          </form>
        </article>
        {% else %}
        <div class="empty">这一列还没有任务</div>
        {% endfor %}
      </section>
      {% endfor %}
    </div>
  </div>
</body>
</html>
"""


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db() -> None:
    with closing(get_connection()) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                assignee TEXT DEFAULT '',
                due_date TEXT DEFAULT '',
                priority TEXT NOT NULL DEFAULT '中',
                status TEXT NOT NULL DEFAULT 'Todo',
                created_at TEXT NOT NULL
            )
            """
        )
        existing_columns = {row[1] for row in conn.execute("PRAGMA table_info(tasks)")}
        if "assignee" not in existing_columns:
            conn.execute("ALTER TABLE tasks ADD COLUMN assignee TEXT DEFAULT ''")
        if "due_date" not in existing_columns:
            conn.execute("ALTER TABLE tasks ADD COLUMN due_date TEXT DEFAULT ''")
        if "priority" not in existing_columns:
            conn.execute("ALTER TABLE tasks ADD COLUMN priority TEXT NOT NULL DEFAULT '中'")
        if "created_at" not in existing_columns:
            conn.execute("ALTER TABLE tasks ADD COLUMN created_at TEXT NOT NULL DEFAULT ''")
            conn.execute(
                "UPDATE tasks SET created_at = ? WHERE created_at = ''",
                (datetime.now().isoformat(timespec="seconds"),),
            )
        conn.commit()


def fetch_grouped_tasks() -> dict[str, list[dict[str, str]]]:
    groups = {column: [] for column in COLUMNS}
    with closing(get_connection()) as conn:
        rows = conn.execute(
            "SELECT id, title, assignee, due_date, priority, status FROM tasks ORDER BY CASE priority WHEN '紧急' THEN 1 WHEN '高' THEN 2 WHEN '中' THEN 3 ELSE 4 END, due_date = '', due_date, id DESC"
        ).fetchall()
    for row in rows:
        task = dict(row)
        if task["status"] not in groups:
            task["status"] = "Todo"
        groups[task["status"]].append(task)
    return groups


@app.route("/")
def index():
    return render_template_string(
        HTML,
        columns=COLUMNS,
        priorities=PRIORITIES,
        priority_colors=PRIORITY_COLORS,
        tasks=fetch_grouped_tasks(),
    )


@app.post("/add")
def add_task():
    title = request.form.get("title", "").strip()
    assignee = request.form.get("assignee", "").strip()
    due_date = request.form.get("due_date", "").strip()
    priority = request.form.get("priority", "中").strip()

    if title:
        if priority not in PRIORITIES:
            priority = "中"
        with closing(get_connection()) as conn:
            conn.execute(
                "INSERT INTO tasks (title, assignee, due_date, priority, status, created_at) VALUES (?, ?, ?, ?, 'Todo', ?)",
                (title, assignee, due_date, priority, datetime.now().isoformat(timespec="seconds")),
            )
            conn.commit()
    return redirect(url_for("index"))


@app.post("/update/<int:task_id>")
def update_task(task_id: int):
    title = request.form.get("title")
    assignee = request.form.get("assignee")
    due_date = request.form.get("due_date")
    priority = request.form.get("priority")
    status = request.form.get("status", "Todo").strip()

    if status not in COLUMNS:
        status = "Todo"
    if priority not in PRIORITIES:
        priority = "中"

    with closing(get_connection()) as conn:
        current = conn.execute("SELECT title, assignee, due_date, priority FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if current:
            conn.execute(
                """
                UPDATE tasks
                SET title = ?,
                    assignee = ?,
                    due_date = ?,
                    priority = ?,
                    status = ?
                WHERE id = ?
                """,
                (
                    (title.strip() if title is not None else current["title"]),
                    (assignee.strip() if assignee is not None else current["assignee"]),
                    (due_date.strip() if due_date is not None else current["due_date"]),
                    priority if priority is not None else current["priority"],
                    status,
                    task_id,
                ),
            )
            conn.commit()
    return redirect(url_for("index"))


@app.post("/delete/<int:task_id>")
def delete_task(task_id: int):
    with closing(get_connection()) as conn:
        conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()
    return redirect(url_for("index"))


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
