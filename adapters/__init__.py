"""Backends that do not work yet. Working ones are registered in vcs.BACKENDS."""
from . import oak

CHALLENGERS = {module.NAME: module for module in (oak,)}
