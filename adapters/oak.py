"""Oak starter, task C5. Not implemented: no result from this file is a measurement.

Guide: teams/C.md#c5-oak. Operations to implement: vcs.VCSBackend.
A server decides merges: find out whether one can run locally.
When it passes test_contract.py, register OakBackend in vcs.BACKENDS.
"""

NAME = "oak"
EXECUTABLE = "oak"
INSTALL_URL = "https://oak.space/"
CAPABILITIES = {"implemented": False, "task": "C5"}


class OakBackend:
    name = NAME

    def __init__(self, root, mode):
        raise NotImplementedError("Oak adapter is not implemented yet (task C5)")
