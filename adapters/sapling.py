"""Sapling starter, task C4. Not implemented: no result from this file is a measurement.

Guide: teams/C.md#c4-sapling. Operations to implement: vcs.VCSBackend.
Start with Git-compatible mode.
When it passes test_contract.py, register SaplingBackend in vcs.BACKENDS.
"""

NAME = "sapling"
EXECUTABLE = "sl"
INSTALL_URL = "https://sapling-scm.com/docs/introduction/installation"
CAPABILITIES = {"implemented": False, "task": "C4"}


class SaplingBackend:
    name = NAME

    def __init__(self, root, mode):
        raise NotImplementedError("Sapling adapter is not implemented yet (task C4)")
