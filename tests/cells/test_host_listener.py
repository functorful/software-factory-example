import socket
import unittest
from unittest import mock

from control_plane.cells.cell import listen_everywhere
from tests.cells import host_listener
from tests.cells.host_listener import HostListener


class HostListenerTest(unittest.TestCase):
    def test_takes_another_port_when_somebody_has_this_one_for_udp(self):
        """It happened once in a full run: a port that is free for TCP was taken for UDP."""
        with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as somebody:
            somebody.bind(("::", 0))
            taken = somebody.getsockname()[1]
            offered = [listen_everywhere(taken)]
            with mock.patch.object(
                host_listener, "listen_everywhere",
                lambda: offered.pop() if offered else listen_everywhere(),
            ):
                listener = HostListener()
            self.addCleanup(listener.close)
            self.assertNotEqual(taken, listener.port)
