import os
from pathlib import Path

try:  # optional .env support without adding a dependency
    for line in (Path(__file__).resolve().parent.parent / ".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"'))
except FileNotFoundError:
    pass

# Claude powers the shopping chatbot (and the list agent) when set; otherwise a stand-in runs.
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-opus-5-5")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
CLIMATIQ_API_KEY = os.getenv("CLIMATIQ_API_KEY", "")
CLIMATIQ_DATA_VERSION = os.getenv("CLIMATIQ_DATA_VERSION", "^21")
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "")
# Signs login tokens. Set your own in .env; the default is only for local hobby use.
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me")
# On Vercel only /tmp is writable, and it is wiped when the function goes cold: use Supabase to keep data.
_default_db = "/tmp/local_db.json" if os.getenv("VERCEL") else str(Path(__file__).resolve().parent.parent / "local_db.json")
LOCAL_DB_PATH = os.getenv("LOCAL_DB_PATH", _default_db)
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")
