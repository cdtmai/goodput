"""Backends that do not work yet. Working ones are registered in vcs.BACKENDS."""
from . import gitbutler, jj, oak, pijul, sapling

CHALLENGERS = {module.NAME: module for module in (jj, pijul, gitbutler, sapling, oak)}
