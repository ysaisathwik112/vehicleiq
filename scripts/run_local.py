"""Launch the app from any working directory: python scripts/run_local.py [--port 8501]"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
port = sys.argv[sys.argv.index("--port") + 1] if "--port" in sys.argv else "8501"
raise SystemExit(subprocess.call([sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"), "--server.port", port], cwd=ROOT))  # noqa: S603 - fixed argv, only the port is user-supplied
