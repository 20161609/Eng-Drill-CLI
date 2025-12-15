# EngDrill (Random CLI)

Random translation drill CLI (ko -> en by default):
- chrF scoring (softened)
- SQLite session logging
- Daily / Monthly / Annual graphs (PNG)
- Pretty terminal tables via rich (optional)

## Quick start
1. Easily start: Click `engdrill.exe` file.
2. Implement in Command Line.
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# optional
copy .env.example .env
# edit if you want

python main.py
```

## Commands

- `ls` / `cats` : list categories
- `use <name|num>` : choose a category
- `quiz <n>` / `q <n>` : start quiz
- `history <n>` : show recent sessions
- `graph daily|monthly|annual [N] [prev|next] [cat] [open]`

### During a quiz (NEW)
While the CLI is waiting for your translation input:
- `stop` / `exit` / `quit` : abort quiz (NOT saved)
- `finish` : end quiz immediately and save what you have so far
