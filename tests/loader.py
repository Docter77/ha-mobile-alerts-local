"""Import the protocol without importing Home Assistant's integration entrypoint."""

import importlib
from pathlib import Path
import sys
import types

ROOT = Path(__file__).resolve().parents[1]
package = types.ModuleType("ma_wire")
package.__path__ = [str(ROOT / "custom_components" / "mobile_alerts_local")]
sys.modules.setdefault("ma_wire", package)


def load(name):
    return importlib.import_module(f"ma_wire.{name}")
