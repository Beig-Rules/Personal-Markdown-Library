"""PyInstaller entry point.

PyInstaller runs the entry script as a top-level module, so it cannot
use package-relative imports (backend/app/__main__.py would crash the
frozen exe with "attempted relative import with no known parent
package"). This root script imports the package properly; the dev
entry `python -m backend.app` keeps working separately.
"""
from backend.app.launcher import main

if __name__ == "__main__":
    raise SystemExit(main())
