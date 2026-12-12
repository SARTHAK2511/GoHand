"""Golden vectors for internal/wsclient.

Registered in gen_golden.GENERATORS as "wsclient". Case fns (args -> want):
  mask [b64 data, b64 mask4] -> b64   wsclient._mask: the word-at-a-time XOR the client uses for frames of 4096+
                                      bytes and for every received masked frame (the Go maskBytes is its one form)
"""
from __future__ import annotations

import base64
import random


def _b(b):
    return base64.b64encode(b).decode("ascii")


def gen():
    import gen_golden as g
    W = g.runtime_submodule("wsclient")
    rnd = random.Random(20261212)
    cases = []
    masks = [b"\x00\x00\x00\x00", b"\xff\xff\xff\xff", b"\x01\x02\x03\x04", bytes(rnd.randrange(256) for _ in range(4))]
    sizes = [0, 1, 2, 3, 4, 5, 7, 8, 125, 126, 127, 4095, 4096, 4097, 9000]
    for i, n in enumerate(sizes):
        data = bytes(rnd.randrange(256) for _ in range(n))
        for j, m in enumerate(masks):
            cases.append({"fn": "mask", "name": f"mask{i}_{j}", "args": [_b(data), _b(m)], "want": _b(W._mask(data, m))})
    return cases
