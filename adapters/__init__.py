"""Backends that do not work yet. Working ones are registered in vcs.BACKENDS."""
from . import gitbutler, oak, sapling

CHALLENGERS = {module.NAME: module for module in (gitbutler, sapling, oak)}
