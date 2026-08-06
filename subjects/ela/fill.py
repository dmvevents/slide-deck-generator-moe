"""ELA fill logic -- thin wrapper around the shared fill_logic module
(the ELA mapping was built directly into fill_logic.py originally)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from fill_logic import fill_deck_from_content  # noqa: re-exported for the registry
