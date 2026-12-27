"""Pijul starter, task C2. Not implemented: no result from this file is a measurement.

Guide: teams/C.md#c2-pijul. Operations to implement: vcs.VCSBackend.
Define what names a verified state when changes are patches.
When it passes test_contract.py, register PijulBackend in vcs.BACKENDS.
"""

NAME = "pijul"
EXECUTABLE = "pijul"
INSTALL_URL = "https://pijul.org/manual/installing.html"
CAPABILITIES = {"implemented": False, "task": "C2"}


class PijulBackend:
    name = NAME

    def __init__(self, root, mode):
        raise NotImplementedError("Pijul adapter is not implemented yet (task C2)")
