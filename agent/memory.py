"""Stage 5. Episodic memory (conversation), working memory (a trimmed window), and structured notes and tasks."""
import re
import sqlite3
import threading


def words(text):
    text = re.sub("[\u064b-\u065f\u0640]", "", text.lower())
    text = text.translate(str.maketrans("أإآى", "اااي"))
    found = re.findall(r"\w+", text)
    return [w[2:] if w.startswith("ال") and len(w) > 4 else w for w in found]


class Memory:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        with self.lock, self.db:
            self.db.executescript("""
              CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, session TEXT, role TEXT, content TEXT);
              CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, text TEXT NOT NULL);
              CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, title TEXT NOT NULL, done INTEGER DEFAULT 0);""")

    def _run(self, sql, args=()):
        with self.lock, self.db:
            return self.db.execute(sql, args).fetchall()

    def remember_turn(self, session, user, assistant):
        for role, content in (("user", user), ("assistant", assistant)):
            self._run("INSERT INTO messages(session,role,content) VALUES(?,?,?)", (session, role, content))

    def window(self, session, budget):
        """The newest whole turns that fit in the budget, oldest first."""
        rows = self._run("SELECT role,content FROM messages WHERE session=? ORDER BY id DESC LIMIT 40", (session,))
        kept, used = [], 0
        for i in range(0, len(rows) - 1, 2):
            turn = rows[i:i + 2]
            used += sum(len(content) for _, content in turn)
            if used > budget:
                break
            kept += turn
        return [{"role": r, "content": c} for r, c in reversed(kept)]

    def save_note(self, text):
        self._run("INSERT INTO notes(text) VALUES(?)", (text,))

    def search_notes(self, query):
        wanted = set(words(query))
        rows = [t for (t,) in self._run("SELECT text FROM notes ORDER BY id DESC")]
        scored = [(len(wanted & set(words(t))), t) for t in rows]
        hits = [t for score, t in sorted(scored, key=lambda x: -x[0]) if score]
        return (hits or rows)[:5]

    def add_task(self, title):
        self._run("INSERT INTO tasks(title) VALUES(?)", (title,))

    def open_tasks(self):
        return [t for (t,) in self._run("SELECT title FROM tasks WHERE done=0 ORDER BY id")]
