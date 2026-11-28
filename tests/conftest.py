import os
import tempfile
from pathlib import Path

os.environ.setdefault("HARVEST_BOX_DB", str(Path(tempfile.mkdtemp()) / "test.db"))
