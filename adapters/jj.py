"""Jujutsu starter, task C1. Not implemented: no result from this file is a measurement.

Guide: teams/C.md#c1-jujutsu. Operations to implement: vcs.VCSBackend.
Conflicts are recorded in commits: publish() must refuse an unresolved one.
When it passes test_contract.py, register JujutsuBackend in vcs.BACKENDS.
"""

NAME = "jj"
EXECUTABLE = "jj"
INSTALL_URL = "https://docs.jj-vcs.dev/latest/install-and-setup/"
CAPABILITIES = {"implemented": False, "task": "C1"}


class JujutsuBackend:
    name = NAME

    def __init__(self, root, mode):
        raise NotImplementedError("Jujutsu adapter is not implemented yet (task C1)")
