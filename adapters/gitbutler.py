"""GitButler starter, task C3. Not implemented: no result from this file is a measurement.

Guide: teams/C.md#c3-gitbutler. Operations to implement: vcs.VCSBackend.
Parallel branches can share a directory: workers must still be isolated.
When it passes test_contract.py, register GitButlerBackend in vcs.BACKENDS.
"""

NAME = "gitbutler"
EXECUTABLE = "but"
INSTALL_URL = "https://docs.gitbutler.com/cli-guides/installation"
CAPABILITIES = {"implemented": False, "task": "C3"}


class GitButlerBackend:
    name = NAME

    def __init__(self, root, mode):
        raise NotImplementedError("GitButler adapter is not implemented yet (task C3)")
