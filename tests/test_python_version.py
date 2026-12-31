import runpy
import sys
import unittest
from unittest import mock

import control_plane


class PythonVersionTest(unittest.TestCase):
    def load_with(self, version: tuple[int, int]) -> None:
        with mock.patch.object(sys, "version_info", version):
            runpy.run_path(control_plane.__file__)

    def test_refuses_an_older_python(self):
        major, minor = control_plane.OLDEST_PYTHON
        self.load_with((major, minor))
        with self.assertRaises(RuntimeError):
            self.load_with((major, minor - 1))
