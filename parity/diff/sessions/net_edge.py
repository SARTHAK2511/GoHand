"""Transport-level failures: TLS to a plain-HTTP server, refused connection, headers/body oddities, proxies."""
from __future__ import annotations

from diffkit import Session
from sessions.chat_edge import raw_server, S, OK as CHAT_OK, CFG, sse, chunk, USAGE
from sessions import resp_edge, anth_edge

SESSIONS = []


class Wrap:
    """The fake server with its URL rewritten."""
    def __init__(self, srv, fn):
        self._s, self.url = srv, fn(srv.url)

    def __getattr__(self, k):
        return getattr(self._s, k)


FAST = {"request_max_retries": 1, "stream_max_retries": 1}
SESSIONS.append(Session(name="netedge_chat_refused", make_server=lambda: Wrap(raw_server([CHAT_OK]), lambda u: "http://127.0.0.1:9"),
                        config={**CFG, **FAST}, url_suffix="/v1", expect_rc=1))
SESSIONS.append(Session(name="netedge_resp_refused", make_server=lambda: Wrap(raw_server([resp_edge.OK]), lambda u: "http://127.0.0.1:9"),
                        config=FAST, url_suffix="/v1", expect_rc=1))
SESSIONS.append(Session(name="netedge_chat_proxy_env", make_server=lambda: raw_server([CHAT_OK]), config=CFG, url_suffix="/v1", expect_rc=None,
                        env={"HTTP_PROXY": "http://127.0.0.1:9", "http_proxy": "http://127.0.0.1:9", "NO_PROXY": "", "no_proxy": ""}))
SESSIONS.append(Session(name="netedge_chat_noproxy_env", make_server=lambda: raw_server([CHAT_OK]), config=CFG, url_suffix="/v1", expect_rc=0,
                        env={"HTTP_PROXY": "http://127.0.0.1:9", "http_proxy": "http://127.0.0.1:9", "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}))
