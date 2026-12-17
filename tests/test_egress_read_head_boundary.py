"""Pin the max_bytes boundary of bench.egress.read_head.

An exactly max_bytes long, terminated head is accepted; an unterminated input of
max_bytes + 1 bytes is rejected as "head too large". Inputs are tiny synthetic
bytes on a local socketpair, and every socket has a timeout so a regression
fails instead of hanging.
"""

import socket
import unittest

import bench.egress as egress

TIMEOUT = 2
HEAD = b"GET / HTTP/1.1\r\nX-Pad: " + b"a" * 20 + b"\r\n\r\n"


class ReadHeadBoundaryTests(unittest.TestCase):
    def pair(self):
        writer, reader = socket.socketpair()
        self.addCleanup(writer.close)
        self.addCleanup(reader.close)
        writer.settimeout(TIMEOUT)
        reader.settimeout(TIMEOUT)
        return writer, reader

    def test_terminated_head_of_exactly_max_bytes_is_accepted(self):
        writer, reader = self.pair()
        writer.sendall(HEAD)
        self.assertEqual(egress.read_head(reader, len(HEAD)), (HEAD, b""))

    def test_unterminated_input_of_max_bytes_plus_one_is_rejected(self):
        max_bytes = 10
        writer, reader = self.pair()
        writer.sendall(b"a" * (max_bytes + 1))
        with self.assertRaises(ValueError) as caught:
            egress.read_head(reader, max_bytes)
        self.assertNotIsInstance(caught.exception, egress.ConnectionClosed)
        self.assertEqual(str(caught.exception), "head too large")

    def test_unterminated_input_of_exactly_max_bytes_is_not_too_large(self):
        # The other side of the boundary: max_bytes unterminated bytes are still
        # within the limit, so a peer that then closes is "connection closed".
        max_bytes = 10
        writer, reader = self.pair()
        writer.sendall(b"a" * max_bytes)
        writer.close()
        with self.assertRaises(egress.ConnectionClosed) as caught:
            egress.read_head(reader, max_bytes)
        self.assertEqual(str(caught.exception), "connection closed")
        self.assertEqual(caught.exception.received, max_bytes)


if __name__ == "__main__":
    unittest.main()
