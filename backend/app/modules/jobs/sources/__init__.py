import sys

from app.core.registry import import_submodules

import_submodules(sys.modules[__name__])
