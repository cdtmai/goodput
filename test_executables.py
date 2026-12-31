import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from adapters import gitbutler, jj, oak, pijul, sapling


class Executables(unittest.TestCase):
    def check(self, override, expected):
        for adapter, variable, version in ((jj, "JJ_BIN", "jj 0"), (pijul, "PIJUL_BIN", "pijul 1"),
                                           (sapling, "SL_BIN", "Sapling 0"), (gitbutler, "BUT_BIN", "but 0")):
            path = override.format(adapter.EXECUTABLE)
            said = subprocess.CompletedProcess([], 0, stdout=version)
            with self.subTest(variable), mock.patch.dict("os.environ", {variable: path}), \
                    mock.patch.object(adapter.shutil, "which", return_value=path), \
                    mock.patch.object(adapter.subprocess, "run", return_value=said):
                self.assertEqual(adapter.executable(), expected.format(adapter.EXECUTABLE))

    def test_a_relative_override_becomes_an_absolute_path(self):
        self.check("tools/{}", f"{Path.cwd()}/tools/{{}}")

    def test_dot_dot_is_left_for_the_system_to_resolve(self):
        self.check("/opt/link/../{}", "/opt/link/../{}")
        self.check("link/../{}", f"{Path.cwd()}/link/../{{}}")

    def test_a_failed_version_probe_is_unusable(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "client"
            exe.touch(0o755)
            for adapter, variable, version in ((sapling, "SL_BIN", "Sapling 0"), (gitbutler, "BUT_BIN", "but 0"),
                                               (oak, "OAK_BIN", oak.VERSION)):
                with mock.patch.dict("os.environ", {variable: str(exe)}):
                    for name, script in (("cannot be launched", "#!/nonexistent\n"),
                                         ("exits with an error", f"#!/bin/sh\necho '{version}'\nexit 1\n")):
                        with self.subTest(variable, probe=name):
                            exe.write_text(script)
                            self.assertIsNone(adapter.executable())
                    with self.subTest(variable, probe="hangs"), mock.patch.object(
                            adapter.subprocess, "run", side_effect=subprocess.TimeoutExpired("client", 90)):
                        self.assertIsNone(adapter.executable())


if __name__ == "__main__":
    unittest.main()
