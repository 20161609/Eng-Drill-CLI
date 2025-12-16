# Functions\shell.py
from __future__ import annotations

from pathlib import Path
from datetime import datetime
import time

from Functions.config import Config
from Functions.corpus import Corpus
from Functions.scorer import Scorer
from Functions.db import DB
from Functions.plotter import save_graph_png, sparkline_report
from Functions.opener import open_file

try:
    from rich.console import Console
    from rich.table import Table
    _RICH = True
    _console = Console()
except Exception:
    _RICH = False
    _console = None


class Shell:
    def __init__(self):
        self.cfg = Config.from_env()
        self.corpus = Corpus(self.cfg.text_root)
        self.scorer = Scorer()
        self.db = DB(self.cfg.db_path)

        self.category = None

        # quiz state
        self.queue = []
        self.cur_src = None
        self.cur_ref = None
        self.awaiting_answer = False
        self.awaiting_quiz_n = False

        # stats
        self.total_questions = 0
        self.current_index = 0
        self.scores = []

        # timing / logging
        self._quiz_started_at_iso = None
        self._quiz_started_mono = None

        # graph paging state
        self._graph_state = {
            "daily": {"limit": 30, "offset": 0},
            "monthly": {"limit": 12, "offset": 0},
            "annual": {"limit": 5, "offset": 0},
        }

        # prompt
        self.default_prompt = ">>> "
        self.prompt = self.default_prompt

        self._startup_banner()

    # ================= UI =================
    def _startup_banner(self):
        root = Path(self.cfg.text_root)
        ok_root = "✅" if root.exists() else "❌"
        ok_src = "✅" if (root / self.cfg.src_lang).exists() else "❌"
        ok_tgt = "✅" if (root / self.cfg.tgt_lang).exists() else "❌"

        db_path = Path(self.cfg.db_path)
        ok_db_dir = "✅" if (db_path.parent.exists() or str(db_path.parent) in {".", ""}) else "❌"

        print("\n" + "═" * 82)
        print("🧩 EngDrill Random CLI | chrF | SQLite Logs | Pretty Graphs (PNG)")
        print("═" * 82)
        print(f"📁 TEXT_ROOT : {self.cfg.text_root}   {ok_root}")
        print(f"🌐 SRC_LANG  : {self.cfg.src_lang}   {ok_src}")
        print(f"🎯 TGT_LANG  : {self.cfg.tgt_lang}   {ok_tgt}")
        print(f"🗄️  DB_PATH   : {self.cfg.db_path}   {ok_db_dir}   (sessions: {self.db.count_sessions()})")
        print(f"📈 CHARTS    : {self.cfg.charts_dir}   (AUTO_OPEN_CHARTS={int(self.cfg.auto_open_charts)})")
        print("💡 Type 'help' for commands   |   Exit: q!")
        print("═" * 82 + "\n")

    # ================= CORE =================
    def fetch(self, cmd: str):
        cmd = cmd.strip()
        if not cmd:
            return

        # waiting for quiz number
        if self.awaiting_quiz_n:
            if cmd.isdigit():
                self.awaiting_quiz_n = False
                self._start_quiz(int(cmd))
            else:
                print("❗ Please enter a number (e.g. 10)\n")
            return

        # waiting for translation answer
        if self.awaiting_answer:
            low = cmd.lower().strip()
            # NEW: quiz interrupt / finish
            if low in {"stop", "exit", "quit"}:
                self._abort_quiz()
                return
            if low == "finish":
                self._finish_quiz()
                return

            self._answer(cmd)
            return

        # commands
        if cmd in {"help", "h", "?"}:
            self._help()
            return

        if cmd in {"ls", "cats"}:
            self._list_categories()
            return

        if cmd.startswith("use "):
            self._use_category(cmd.split(maxsplit=1)[1])
            return

        if cmd in {"quiz", "q"}:
            print("🎲 How many questions? Enter a number (e.g. 10)\n")
            self.awaiting_quiz_n = True
            return

        if cmd.startswith("quiz ") or cmd.startswith("q "):
            parts = cmd.split()
            if len(parts) == 2 and parts[1].isdigit():
                self._start_quiz(int(parts[1]))
            else:
                print("❗ Usage: quiz <number>\n")
            return

        # ================= history (NEW: grouped default daily) =================
        if cmd in {"history", "hist", "log", "records"}:
            self._history_agg("daily")
            return

        if cmd.startswith(("history ", "hist ", "log ", "records ")):
            parts = cmd.split()
            if len(parts) < 2:
                self._history_agg("daily")
                return

            arg = parts[1].lower().strip()

            # keep old behavior: history 50 => raw session list
            if arg.isdigit():
                self._history_sessions(int(arg))
                return

            # grouped modes
            if arg in {"daily", "d"}:
                mode = "daily"
            elif arg in {"monthly", "m"}:
                mode = "monthly"
            elif arg in {"annual", "yearly", "year", "y"}:
                mode = "annual"
            else:
                print("❗ Usage: history [daily|monthly|annual] [N]   OR   history <number>\n")
                return

            n = None
            if len(parts) >= 3 and parts[2].isdigit():
                n = int(parts[2])

            self._history_agg(mode, n)
            return
        # =====================================================================

        if cmd in {"db"}:
            print(f"🗄️  DB_PATH: {self.cfg.db_path}\n")
            return

        if cmd.startswith("graph"):
            self._graph(cmd)
            return

        print("❓ Unknown command. Type 'help'.\n")

    # ================= COMMANDS =================
    def _help(self):
        print(
            "\n📖 Commands\n"
            "──────────────────────────────────────────────────────────────────────────\n"
            "📂 ls / cats                      : list available categories\n"
            "🎯 use <name|num>                 : select category\n"
            "🎲 quiz <n>                       : start random quiz\n"
            "🗂️  history                       : grouped daily history (default)\n"
            "🗂️  history daily|monthly|annual [N]\n"
            "                                 : grouped history by bucket (optional N buckets)\n"
            "🗂️  history <n>                   : raw session list (last n sessions)\n"
            "📈 graph <daily|monthly|annual> [N] [prev|next] [cat] [open]\n"
            "   - daily default: 30 buckets | monthly: 12 | annual: 5\n"
            "   - prev/next pages through older/newer buckets\n"
            "   - 'cat' filters to current selected category\n"
            "   - 'open' opens the PNG right away\n"
            "   - AUTO_OPEN_CHARTS=1 can make ALL graphs auto-open\n"
            "🗄️  db                             : show DB path\n"
            "🚪 q!                             : quit program\n"
            "\n🧨 During a quiz (while typing answers)\n"
            "   - stop / exit / quit            : abort quiz (NOT saved)\n"
            "   - finish                        : finish now and SAVE progress\n"
            "──────────────────────────────────────────────────────────────────────────\n"
        )

    def _list_categories(self):
        src = set(self.corpus.categories(self.cfg.src_lang))
        tgt = set(self.corpus.categories(self.cfg.tgt_lang))
        cats = sorted(src & tgt)

        print("\n📚 Available Categories")
        print("─" * 82)

        if not cats:
            print("❌ No categories found.")
            print("─" * 82 + "\n")
            return

        for i, c in enumerate(cats, start=1):
            print(f"  {i:>2}. 📄 {c}")

        print("─" * 82)
        print("👉 Select with: use <category> or use <number>\n")

    def _use_category(self, arg: str):
        src = set(self.corpus.categories(self.cfg.src_lang))
        tgt = set(self.corpus.categories(self.cfg.tgt_lang))
        cats = sorted(src & tgt)

        if not cats:
            print("❌ No categories available. Run ls first.\n")
            return

        if arg.isdigit():
            idx = max(0, min(int(arg) - 1, len(cats) - 1))
            self.category = cats[idx]
        else:
            self.category = arg

        if self.category not in cats:
            print("❌ Invalid category. Run ls to check.\n")
            return

        self.prompt = f"[{self.category}] {self.default_prompt}"
        print(f"\n📂 Category selected: {self.category}")
        print('(Start with "quiz Number")\n')

    # ------- history: raw sessions (old behavior) -------
    def _history_sessions(self, n: int):
        rows = self.db.list_sessions(limit=n)
        total = self.db.count_sessions()

        if not rows:
            print("\n🗂️  Session History\n" + "─" * 82)
            print("❌ No history yet. Finish at least one quiz session.\n")
            return

        def fmt_time(sec: int) -> str:
            m = sec // 60
            s = sec % 60
            return f"{m:02d}:{s:02d}"

        if _RICH and _console is not None:
            table = Table(title="Session History (Raw)", show_lines=False)
            table.add_column("ID", justify="right")
            table.add_column("DATE", justify="left")
            table.add_column("CAT", justify="left")
            table.add_column("Q", justify="right")
            table.add_column("AVG", justify="right")
            table.add_column("TIME", justify="right")

            for r in rows:
                dt = (r.started_at or "")[:19].replace("T", " ")
                table.add_row(
                    str(r.id),
                    dt,
                    (r.category or "")[:16],
                    str(r.questions),
                    f"{r.avg_score:.2f}",
                    fmt_time(r.duration_sec),
                )
            _console.print(table)
            _console.print(f"Total sessions: {total} | Showing: {len(rows)}\n")
        else:
            print("\n🗂️  Session History (Raw)")
            print("─" * 82)
            print(f"{'ID':>4}  {'DATE':<19}  {'CAT':<16}  {'Q':>3}  {'AVG':>6}  {'TIME':>7}")
            print("-" * 82)
            for r in rows:
                dt = (r.started_at or "")[:19].replace("T", " ")
                cat = (r.category or "")[:16]
                print(f"{r.id:>4}  {dt:<19}  {cat:<16}  {r.questions:>3}  {r.avg_score:>6.2f}  {fmt_time(r.duration_sec):>7}")
            print("─" * 82)
            print(f"Total sessions: {total}  |  Showing: {len(rows)}\n")

    # (optional safety alias if you had older calls somewhere)
    def _history(self, n: int):
        self._history_sessions(n)

    # ------- history: grouped (daily/monthly/annual) -------
    def _history_agg(self, mode: str, n: int | None = None):
        mode = mode.lower().strip()

        if n is None:
            n = 30 if mode == "daily" else (12 if mode == "monthly" else 10)
        n = max(1, min(int(n), 500))

        try:
            rows = self.db.aggregate(mode=mode, limit=n, offset=0, category=None)
        except Exception as e:
            print(f"⚠️  History error: {e}\n")
            return

        if not rows:
            print("\n🗂️  History (Grouped)\n" + "─" * 82)
            print("❌ No history yet. Finish at least one quiz session.\n")
            return

        rows = list(reversed(rows))  # old -> new

        def fmt_time(sec: int) -> str:
            m = sec // 60
            s = sec % 60
            h = m // 60
            m2 = m % 60
            if h > 0:
                return f"{h:d}:{m2:02d}:{s:02d}"
            return f"{m2:02d}:{s:02d}"

        title = f"History (Grouped: {mode.upper()})"

        if _RICH and _console is not None:
            table = Table(title=title, show_lines=False)
            table.add_column("BUCKET", justify="left")
            table.add_column("AVG", justify="right")
            table.add_column("SESS", justify="right")
            table.add_column("Q", justify="right")
            table.add_column("TIME", justify="right")

            for r in rows:
                table.add_row(
                    str(r.bucket),
                    f"{r.avg_score:.2f}",
                    str(r.sessions),
                    str(r.questions),
                    fmt_time(r.duration_sec),
                )
            _console.print(table)
            _console.print()
        else:
            print("\n🗂️  " + title)
            print("─" * 82)
            print(f"{'BUCKET':<12}  {'AVG':>6}  {'SESS':>5}  {'Q':>6}  {'TIME':>10}")
            print("-" * 82)
            for r in rows:
                print(
                    f"{str(r.bucket):<12}  "
                    f"{r.avg_score:>6.2f}  "
                    f"{r.sessions:>5}  "
                    f"{r.questions:>6}  "
                    f"{fmt_time(r.duration_sec):>10}"
                )
            print("─" * 82 + "\n")

    def _graph(self, cmd: str):
        parts = cmd.split()
        if len(parts) < 2:
            print("❗ Usage: graph daily|monthly|annual [N] [prev|next] [cat] [open]\n")
            return

        mode = parts[1].lower()
        if mode in {"year", "yearly"}:
            mode = "annual"
        if mode not in {"daily", "monthly", "annual"}:
            print("❗ graph mode must be one of: daily, monthly, annual\n")
            return

        st = self._graph_state[mode]
        limit = st["limit"]
        offset = st["offset"]

        tokens = [t.lower() for t in parts[2:]]
        filter_cat = None
        want_open = self.cfg.auto_open_charts or ("open" in tokens)

        if "cat" in tokens:
            if not self.category:
                print("❗ 'cat' filter requires a selected category first (use <name|num>)\n")
                return
            filter_cat = self.category

        for t in tokens:
            if t.isdigit():
                limit = max(1, min(int(t), 500))
                offset = 0
                break

        if "prev" in tokens:
            offset += limit
        if "next" in tokens:
            offset = max(0, offset - limit)

        st["limit"] = limit
        st["offset"] = offset

        try:
            rows = self.db.aggregate(mode=mode, limit=limit, offset=offset, category=filter_cat)
        except Exception as e:
            print(f"⚠️  Graph error: {e}\n")
            return

        if not rows:
            print("❌ No data to graph yet. Do some quizzes first.\n")
            return

        rows = list(reversed(rows))
        buckets = [r.bucket for r in rows]
        avgs = [r.avg_score for r in rows]
        sess = [r.sessions for r in rows]

        roll = 7 if mode == "daily" else (3 if mode == "monthly" else 2)

        now_tag = datetime.now().strftime("%Y%m%d_%H%M%S")
        cat_tag = f"_{filter_cat}" if filter_cat else ""
        out = Path(self.cfg.charts_dir) / f"graph_{mode}{cat_tag}_{now_tag}.png"

        title = f"EngDrill Progress ({mode.upper()})"
        subtitle = None
        if filter_cat:
            subtitle = f"category: {filter_cat}"

        try:
            summary = save_graph_png(
                buckets=buckets,
                avg_scores=avgs,
                sessions=sess,
                title=title,
                out_path=out,
                rolling_window=roll,
                subtitle=subtitle,
            )
        except Exception as e:
            print(f"⚠️  {e}\n")
            return

        total_sessions = int(sum(sess))
        window_avg = float(sum(avgs) / len(avgs))

        print("\n📈 Graph generated!")
        print("─" * 82)
        print(f"✅ Saved: {out}")
        print(f"📊 Window avg: {window_avg:.2f} | BEST: {summary.best_bucket} ({summary.best_score:.2f}) | NOW: {summary.last_bucket} ({summary.last_score:.2f}) | Sessions: {total_sessions}")
        print(f"✨ Sparkline: {sparkline_report(buckets, avgs)}")
        print("─" * 82)

        if want_open:
            opened = open_file(out)
            if opened:
                print("🖼️  Opened in your default image viewer.\n")
            else:
                print("⚠️  Couldn't auto-open (viewer not available). Path printed above.\n")
        else:
            print("Tip: add 'open' → graph daily open  |  or set AUTO_OPEN_CHARTS=1\n")

    # ================= QUIZ =================
    def _start_quiz(self, n: int):
        if not self.category:
            print("❗ Select a category first using: use <category>\n")
            return

        self.queue = self.corpus.random_samples(
            self.cfg.src_lang, self.cfg.tgt_lang, self.category, n
        )

        if not self.queue:
            print("❌ No sentence pairs found.\n")
            return

        self.total_questions = len(self.queue)
        self.current_index = 0
        self.scores = []

        self._quiz_started_at_iso = datetime.now().isoformat(timespec="seconds")
        self._quiz_started_mono = time.monotonic()

        self.prompt = ""

        print("═" * 82)
        print(f"🎲 Random Quiz Started! - {self.category}")
        print("(Type 'stop' to abort (no save) | 'finish' to save now)")

        self._next_question()

    def _next_question(self):
        if not self.queue:
            self._print_summary()
            return

        self.cur_src, self.cur_ref = self.queue.pop(0)
        self.current_index += 1
        self.awaiting_answer = True

        print(f"\n[{self.category} - {self.current_index}/{self.total_questions}]")
        print(f"🌐 Source ({self.cfg.src_lang.upper()}): {self.cur_src}")
        print(f"✏️ Target ({self.cfg.tgt_lang.upper()}): ", end="")

    def _answer(self, hyp: str):
        score = self.scorer.score(self.cur_ref, hyp)
        emoji = self._score_emoji(score)
        self.scores.append(score)

        print(f"\n- Score: {score:.2f} / 100 {emoji}")
        print(f'- Reference: "{self.cur_ref}"')

        self.awaiting_answer = False
        self._next_question()

    # NEW: abort / finish handlers
    def _abort_quiz(self):
        print("\n⛔ Quiz aborted. Progress NOT saved.\n")

        self.queue = []
        self.cur_src = None
        self.cur_ref = None
        self.awaiting_answer = False
        self.awaiting_quiz_n = False

        self.total_questions = 0
        self.current_index = 0
        self.scores = []

        self._quiz_started_at_iso = None
        self._quiz_started_mono = None

        if self.category:
            self.prompt = f"[{self.category}] {self.default_prompt}"
        else:
            self.prompt = self.default_prompt

    def _finish_quiz(self):
        # finish immediately and save whatever is already answered
        self.awaiting_answer = False
        self.queue = []  # drop remaining questions
        self._print_summary()

    # ================= SUMMARY =================
    def _print_summary(self):
        if not self.scores:
            print("\n❌ No answers recorded.")
            # restore prompt/timers even if nothing to save
            if self.category:
                self.prompt = f"[{self.category}] {self.default_prompt}"
            else:
                self.prompt = self.default_prompt
            self._quiz_started_at_iso = None
            self._quiz_started_mono = None
            return

        avg = sum(self.scores) / len(self.scores)
        emoji = self._score_emoji(avg)

        ended_at_iso = datetime.now().isoformat(timespec="seconds")
        duration_sec = 0
        if self._quiz_started_mono is not None:
            duration_sec = int(time.monotonic() - self._quiz_started_mono)

        print()
        print("─" * 82)
        print("[📊 Session Summary]")
        print()
        print(f"- Category  : {self.category}")
        print(f"- Questions : {len(self.scores)}")
        print(f"- Average   : {avg:.2f} / 100 {emoji}")
        print(f"- Time      : {duration_sec // 60:02d}:{duration_sec % 60:02d}")
        print("═" * 82 + "\n")

        try:
            self.db.insert_session(
                started_at=self._quiz_started_at_iso or ended_at_iso,
                ended_at=ended_at_iso,
                duration_sec=duration_sec,
                category=str(self.category),
                questions=len(self.scores),
                avg_score=float(avg),
            )
            print("✅ Saved to DB. (use: history)\n")
        except Exception as e:
            print(f"⚠️  Failed to save session: {e}\n")

        if self.category:
            self.prompt = f"[{self.category}] {self.default_prompt}"
        else:
            self.prompt = self.default_prompt

        self._quiz_started_at_iso = None
        self._quiz_started_mono = None

    # ================= UTIL =================
    def _score_emoji(self, score: float) -> str:
        if score >= 90:
            return "🤩"
        if score >= 75:
            return "😄"
        if score >= 60:
            return "🙂"
        if score >= 40:
            return "😐"
        if score >= 20:
            return "😕"
        return "😵"
