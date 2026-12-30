import subprocess
import unittest
from pathlib import Path
from unittest import mock

from adapters import gitbutler, jj, pijul, sapling


class Executables(unittest.TestCase):
    def test_a_relative_override_becomes_an_absolute_path(self):
        for adapter, variable, version in ((jj, "JJ_BIN", "jj 0"), (pijul, "PIJUL_BIN", "pijul 1"),
                                           (sapling, "SL_BIN", "Sapling 0"), (gitbutler, "BUT_BIN", "but 0")):
            relative = f"tools/{adapter.EXECUTABLE}"
            said = subprocess.CompletedProcess([], 0, stdout=version)
            with self.subTest(variable), mock.patch.dict("os.environ", {variable: relative}), \
                    mock.patch.object(adapter.shutil, "which", return_value=relative), \
                    mock.patch.object(adapter.subprocess, "run", return_value=said):
                self.assertEqual(adapter.executable(), str(Path.cwd() / relative))


if __name__ == "__main__":
    unittest.main()
