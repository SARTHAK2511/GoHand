"""Golden vectors for internal/auth: auth.py's pure helpers (base64url, JWT claims, error codes, urlencode, ID-token
checks, token-response application), the auth.json store, the ChatGPT sign-in flow (PKCE authorize URL, the token
exchange, refresh, revocation) and Google Application Default Credentials, each run against scripted local servers.

Time, secrets and uuid4 are replaced inside the auth module so every vector is deterministic; the Go tests install the
same values through the package's hooks (see installHooks in internal/auth/golden_test.go):
  now = 1700000000.25, saved_at = "2023-11-14T22:13:20Z", token_bytes(n) = 0,1,2,..; the first token_urlsafe(32) is
  base64url(100,101,..), the second base64url(150,151,..); uuid4() = 00000000-0000-4000-8000-000000000001."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import tempfile
import threading
import time as _time
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

NOW = 1700000000.25
FAR = 4102444800            # year 2100
UUID = uuid.UUID("00000000-0000-4000-8000-000000000001")


def _auth():
    import gen_golden as g
    return g.runtime_submodule("auth")


class _Time:
    def __init__(self):
        self.sleeps = []

    def time(self):
        return NOW

    def sleep(self, s):
        self.sleeps.append(s)

    def strftime(self, fmt, t=None):
        return _time.strftime(fmt, t if t is not None else _time.gmtime(NOW))

    def gmtime(self, *a):
        return _time.gmtime(*(a or (NOW,)))


class _Secrets:
    def __init__(self):
        self.n = 0

    def token_bytes(self, n=32):
        return bytes(range(n))

    def token_urlsafe(self, n=32):
        base = 100 + 50 * self.n
        self.n += 1
        return base64.urlsafe_b64encode(bytes((base + i) % 256 for i in range(n))).rstrip(b"=").decode()


class _Uuid:
    @staticmethod
    def uuid4():
        return UUID


def jwt(claims, header=None):
    def enc(o):
        return base64.urlsafe_b64encode(json.dumps(o).encode()).rstrip(b"=").decode()
    return f"{enc(header or {'alg': 'none'})}.{enc(claims)}.sig"


class Server:
    """Scripted local server: routes maps path -> list of responses (status, body) used in order (the last one
    repeats), or a callable (method, path, headers, body) -> response."""

    def __init__(self, routes):
        self.routes, self.count, self.requests = routes, {}, []
        srv = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _do(self):
                n = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(n).decode() if n else ""
                path = self.path.split("?")[0]
                srv.requests.append({"method": self.command, "path": self.path, "body": body,
                                     "headers": {k.lower(): v for k, v in sorted(self.headers.items())
                                                 if k.lower() in ("content-type", "accept", "authorization")}})
                r = srv.routes.get(path)
                if callable(r):
                    resp = r(self.command, path, dict(self.headers), body)
                elif r is None:
                    resp = (404, "{}")
                else:
                    k = srv.count.get(path, 0)
                    srv.count[path] = k + 1
                    resp = r[min(k, len(r) - 1)]
                data = resp[1].replace("{BASE}", srv.url).encode()
                self.send_response(resp[0])
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = _do

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def recorded(self):
        return [{**r, "body": r["body"].replace(self.url, "{BASE}")} for r in self.requests]


_JWT = re.compile(r"[A-Za-z0-9_-]+\.([A-Za-z0-9_-]+)\.sig")


def _jwt_norm(s, base):
    """The test ID tokens carry the server's address as their issuer: put the placeholder in its place."""
    def fix(m):
        raw = base64.urlsafe_b64decode(m.group(1) + "=" * (-len(m.group(1)) % 4)).decode().replace(base, "{BASE}")
        return m.group(0).replace(m.group(1), base64.urlsafe_b64encode(raw.encode()).rstrip(b"=").decode())
    return _JWT.sub(fix, s)


def _norm(s, base, port=None, home=None):
    if isinstance(s, str):
        if base:
            s = _jwt_norm(s, base)
        if base:
            s = s.replace(urllib.parse.quote(base, safe=""), "{BASE}").replace(base, "{BASE}")
        if port:
            s = s.replace(f"127.0.0.1%3A{port}", "127.0.0.1%3A{PORT}").replace(f"127.0.0.1:{port}", "127.0.0.1:{PORT}")
        if home:
            s = s.replace(home, "{HOME}")
    return s


def _norm_val(v, base, port, home):
    if isinstance(v, str):
        return _norm(v, base, port, home)
    if isinstance(v, (list, tuple)):
        return [_norm_val(x, base, port, home) for x in v]
    if isinstance(v, dict):
        return {k: _norm_val(x, base, port, home) for k, x in v.items()}
    return v


def _err(e, base="", port=None, home=None, msg=True):
    out = {"type": type(e).__name__}
    if msg:
        out["msg"] = _norm(str(e), base, port, home)
    return out


def _run(fn):
    try:
        return fn()
    except Exception:                                            # noqa: BLE001
        return {"error": True}


def login(auth, store, srv, opts, shared, port):
    """auth.login with a scripted browser: it calls the authorize URL's redirect_uri back with the given queries."""
    notes = []
    callbacks = opts.get("callbacks") or [{"code": "CODE", "client_id": "client-issued-1"}]

    def browser(url):
        q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).items()}
        shared["nonce"], shared["query"] = q["nonce"], q
        port[0] = urllib.parse.urlsplit(q["redirect_uri"]).port

        def go():
            for cb in callbacks:
                params = dict(cb)
                params["state"] = q["state"] if params.pop("good_state", True) else "wrong"
                try:
                    urllib.request.urlopen(q["redirect_uri"] + "?" + urllib.parse.urlencode(params), timeout=5).read()
                except Exception:                                # noqa: BLE001
                    pass
        threading.Thread(target=go, daemon=True).start()

    def token_route(method, path, headers, body):
        form = {k: v[0] for k, v in urllib.parse.parse_qs(body).items()}
        if opts.get("token_status", 200) != 200:
            return opts["token_status"], opts.get("token_body", "{}")
        claims = {"iss": opts.get("iss", srv.url), "aud": opts.get("aud", form.get("client_id")),
                  "nonce": opts.get("nonce", shared.get("nonce")), "exp": opts.get("exp", FAR),
                  "sub": opts.get("sub", "user-1"), "email": opts.get("email", "a@example.com")}
        resp = {"access_token": "AT-1", "refresh_token": "RT-1", "expires_in": 3600, "token_type": "Bearer",
                "scope": opts.get("scope", auth.SCOPE)}
        if not opts.get("no_id_token"):
            resp["id_token"] = jwt(claims)
        return 200, json.dumps(resp)

    srv.routes["/api/accounts/oauth/token"] = token_route
    acct, first = auth.login(store, new_account=opts.get("new_account", False), port=0, open_browser=browser,
                             notify=notes.append, timeout=opts.get("timeout", 20))
    return {"acct": acct, "first": first, "notes": notes, "authorize": shared["query"]}


def scenario(auth, case):
    """Run a list of ops against a fresh FREEHAND_HOME and a scripted server. Records results, files and requests."""
    t, sec = _Time(), _Secrets()
    auth.time, auth.secrets, auth.uuid = t, sec, _Uuid
    auth._google.clear()
    auth._PRIVATE_HOMES.clear()
    tmp = tempfile.mkdtemp()
    home = os.path.join(tmp, "home")
    os.makedirs(home)
    srv = Server(dict(case.get("routes") or {}))
    shared, port, results = {}, [None], []
    names = ("FREEHAND_HOME", "FREEHAND_AUTH_BASE", "GOOGLE_APPLICATION_CREDENTIALS", "CLOUDSDK_CONFIG")
    saved = {k: os.environ.get(k) for k in names}
    for k in names:
        os.environ.pop(k, None)
    os.environ["FREEHAND_HOME"] = home
    os.environ["FREEHAND_AUTH_BASE"] = srv.url + ("/" if case.get("base_slash") else "")
    for k, v in (case.get("env") or {}).items():
        os.environ[k] = v.replace("{HOME}", home)
    for name, text in (case.get("files") or {}).items():
        p = Path(home) / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text.replace("{BASE}", srv.url).replace("{HOME}", home), encoding="utf-8")
    try:
        store = auth.Store()
        for op in case["ops"]:
            kind = op[0]
            try:
                if kind == "api_keys":
                    r = store.api_keys()
                elif kind == "set_api_key":
                    r = store.set_api_key(op[1], op[2])
                elif kind == "has_login":
                    r = store.has_login()
                elif kind == "active":
                    r = store.active()
                elif kind == "host_id":
                    r = store.host_id()
                elif kind == "access_token":
                    r = store.access_token(op[1])
                elif kind == "logout":
                    r = auth.logout(store)
                elif kind == "list_models":
                    r = auth.list_models(op[1], srv.url + op[2])
                elif kind == "google_token":
                    r = auth.google_token(op[1])
                elif kind == "google_problem":
                    r = auth.google_problem()
                elif kind == "google_file":
                    r = auth.google_credentials_file()
                    r = str(r) if r else None
                elif kind == "login":
                    r = login(auth, store, srv, op[1], shared, port)
                else:
                    raise ValueError(kind)
                results.append({"ok": _norm_val(r, srv.url, port[0], home)})
            except Exception as e:                               # noqa: BLE001
                results.append({"error": _err(e, srv.url, port[0], home, msg=kind != "google_token")})
        files = {}
        for p in sorted(Path(home).rglob("*")):
            if p.is_file():
                files[str(p.relative_to(home))] = _norm(p.read_text(encoding="utf-8"), srv.url)
        reqs = srv.recorded()
        for r in reqs:
            if port[0]:
                r["body"] = _norm(r["body"], "", port[0])
            if case.get("form_requests"):                        # Google: headers and field order are the library's business
                r["headers"] = {}
            if case.get("form_requests") and r["body"]:
                r["body"] = {k: v[0] for k, v in sorted(urllib.parse.parse_qs(r["body"]).items())}
        return {"results": results, "files": files, "requests": reqs, "sleeps": t.sleeps}
    finally:
        srv.close()
        for k, v in saved.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


def gen():
    auth = _auth()
    auth.time, auth.secrets, auth.uuid = _Time(), _Secrets(), _Uuid
    cases = []

    def add(fn, name, args, want):
        cases.append({"fn": fn, "name": name, "args": args, "want": want})

    for h in ["", "00", "ff00fe", "fbff", "68656c6c6f", "0102030405"]:
        add("b64url", h, [h], auth.b64url(bytes.fromhex(h)))
    verifier = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
    add("pkce_challenge", "rfc7636", [verifier], auth.b64url(hashlib.sha256(verifier.encode()).digest()))
    for name, fields in [("basic", [["a", "b"], ["c", "d e"]]),
                         ("special", [["redirect_uri", "http://127.0.0.1:1455/auth/callback"], ["scope", "openid profile email"],
                                      ["x", "~._-*!'()"], ["u", "é中\U0001f600"], ["p", "a&b=c+d%e/f?g"]]),
                         ("empty", [["k", ""]]), ("none", [])]:
        add("urlencode", name, [fields], urllib.parse.urlencode([tuple(f) for f in fields]))

    tokens = {
        "full": jwt({"iss": "https://auth.openai.com", "aud": "c1", "nonce": "n1", "exp": FAR, "sub": "s", "email": "e"}),
        "pad2": "a." + base64.urlsafe_b64encode(b'{"a":1}').decode().rstrip("=") + ".c",
        "empty-obj": "a.e30.c", "no-dot": "abc", "empty": "", "bad-b64": "a.!!.c", "bad-json": "a.bm90anNvbg.c",
        "unicode": jwt({"name": "é中", "n": 1.5, "i": 10**20}), "one-part-dot": "a.",
    }
    for name, tok in tokens.items():
        add("jwt_claims", name, [tok], _run(lambda: auth.jwt_claims(tok)))

    bodies = ['{"error": "invalid_grant"}', '{"error": {"code": "refresh_token_reused"}}', '{"error": {"type": "t"}}',
              '{"error": {"code": "", "type": "t2"}}', '{"error": {}}', '{"error": null, "code": "top"}', '{"code": "top"}',
              '[]', 'not json', '', '{"error": "", "code": "c"}']
    for i, b in enumerate(bodies):
        add("error_code", f"body-{i}", [b], auth.error_code(b))

    base = "https://auth.openai.com"
    good = {"iss": base, "aud": "c1", "nonce": "n1", "exp": FAR, "sub": "s"}

    def without(k):
        return {a: b for a, b in good.items() if a != k}
    idcases = {
        "ok": (good, "c1", "n1"), "aud-list": ({**good, "aud": ["x", "c1"]}, "c1", "n1"),
        "aud-wrong": ({**good, "aud": "zz"}, "c1", "n1"), "aud-none": (without("aud"), "c1", "n1"),
        "iss-wrong": ({**good, "iss": "https://evil"}, "c1", "n1"), "iss-slash": ({**good, "iss": base + "/"}, "c1", "n1"),
        "expired": ({**good, "exp": 1}, "c1", "n1"), "exp-missing": (without("exp"), "c1", "n1"),
        "exp-within-skew": ({**good, "exp": NOW - 30}, "c1", "n1"), "exp-just-expired": ({**good, "exp": NOW - 61}, "c1", "n1"),
        "exp-str": ({**good, "exp": "4102444800"}, "c1", "n1"),
        "nonce-wrong": ({**good, "nonce": "other"}, "c1", "n1"), "nonce-missing": (without("nonce"), "c1", "n1"),
        "sub-missing": (without("sub"), "c1", "n1"), "sub-empty": ({**good, "sub": ""}, "c1", "n1"),
    }
    for name, (claims, cid, nonce) in idcases.items():
        tok = jwt(claims)
        add("check_id_token", name, [tok, cid, nonce], _run(lambda: auth.check_id_token(tok, cid, nonce)))
    add("check_id_token", "malformed", ["x", "c1", "n1"], {"error": True})

    acct0 = {"client_id": "c", "scopes": ["old"]}
    base_tok = {"access_token": "a", "refresh_token": "r"}
    for name, acct, tok in [
        ("plan", {}, {**base_tok, "expires_in": 3600, "scope": f"openid {auth.PLAN_SCOPE}"}),
        ("no-plan", {}, {**base_tok, "expires_in": 60, "scope": "openid"}),
        ("keep-scopes", acct0, {**base_tok, "expires_in": 60}),
        ("empty-scope-keeps", acct0, {**base_tok, "expires_in": 60, "scope": "  "}),
        ("id-token", {"id_token": "old"}, {**base_tok, "expires_in": 5, "id_token": "new", "token_type": "mac"}),
        ("id-token-kept", {"id_token": "old"}, {**base_tok, "expires_in": 5}),
        ("missing-refresh", {}, {"access_token": "a", "expires_in": 5}),
        ("missing-access", {}, {"refresh_token": "r", "expires_in": 5}),
        ("missing-expires", {}, base_tok), ("zero-expires", {}, {**base_tok, "expires_in": 0}),
        ("float-expires", {"x": 1}, {**base_tok, "expires_in": 12.5}),
        ("str-expires", {}, {**base_tok, "expires_in": "30"}),
        ("order", {"saved_at": "x", "plan_usage": True, "email": "e"}, {**base_tok, "expires_in": 1}),
    ]:
        a = json.loads(json.dumps(acct))

        def run(a=a, tok=tok):
            auth._apply_token_response(a, tok)
            return a
        add("apply_token_response", name, [acct, tok], _run(run))

    acct = {"subject": "user-1", "email": "a@example.com", "issuer": "{BASE}", "client_id": "client-1",
            "ext_agent_host_id": "urn:uuid:h", "access_token": "AT-old", "refresh_token": "RT-old", "token_type": "Bearer",
            "expires_at": NOW + 10, "scopes": ["openid", auth.PLAN_SCOPE], "plan_usage": True,
            "saved_at": "2023-01-01T00:00:00Z", "id_token": "IDT"}

    def store_file(a=acct):
        return json.dumps({"active": "user-1", "accounts": {"user-1": a}}, indent=1) + "\n"
    fresh = {**acct, "expires_at": NOW + 3600}
    refresh_ok = (200, json.dumps({"access_token": "AT-new", "refresh_token": "RT-new", "expires_in": 3600,
                                   "scope": f"openid {auth.PLAN_SCOPE}"}))
    tokpath = "/api/accounts/oauth/token"
    disco = "/.well-known/openid-configuration"
    rev = (200, json.dumps({"revocation_endpoint": "{BASE}/revoke"}))
    scenarios = {
        "empty-store": {"ops": [["api_keys"], ["has_login"], ["active"], ["access_token", False], ["host_id"], ["host_id"]]},
        "api-keys": {"ops": [["set_api_key", "OPENAI_API_KEY", "sk-1"], ["set_api_key", "A", "é"], ["set_api_key", "X", None],
                             ["set_api_key", "OPENAI_API_KEY", None], ["api_keys"], ["set_api_key", "OPENAI_API_KEY", None]]},
        "api-keys-filtered": {"files": {"auth.json": json.dumps({"api_keys": {"A": "x", "B": "", "C": 5, "D": "y"}})},
                              "ops": [["api_keys"]]},
        "api-keys-not-dict": {"files": {"auth.json": json.dumps({"api_keys": [1]})}, "ops": [["api_keys"], ["set_api_key", "A", "v"]]},
        "has-login": {"files": {"auth.json": store_file()}, "ops": [["has_login"], ["active"]]},
        "has-login-no-plan": {"files": {"auth.json": store_file({**acct, "plan_usage": False})}, "ops": [["has_login"]]},
        "has-login-bad-active": {"files": {"auth.json": json.dumps({"active": "nobody", "accounts": {}})},
                                 "ops": [["has_login"], ["active"]]},
        "token-fresh": {"files": {"auth.json": store_file(fresh)}, "ops": [["access_token", False]]},
        "token-near-expiry-refreshes": {"files": {"auth.json": store_file()}, "routes": {tokpath: [refresh_ok]},
                                        "ops": [["access_token", False], ["access_token", False]]},
        "token-forced": {"files": {"auth.json": store_file(fresh)}, "routes": {tokpath: [refresh_ok]},
                         "ops": [["access_token", True]]},
        "token-no-refresh-token": {"files": {"auth.json": store_file({**acct, "refresh_token": ""})},
                                   "ops": [["access_token", False]]},
        "token-terminal-error": {"files": {"auth.json": store_file()},
                                 "routes": {tokpath: [(400, json.dumps({"error": "invalid_grant"}))]},
                                 "ops": [["access_token", False], ["access_token", False], ["has_login"]]},
        "token-terminal-nested": {"files": {"auth.json": store_file()},
                                  "routes": {tokpath: [(401, json.dumps({"error": {"code": "refresh_token_reused"}}))]},
                                  "ops": [["access_token", False]]},
        "token-temp-error": {"files": {"auth.json": store_file()},
                             "routes": {tokpath: [(500, json.dumps({"error": {"type": "server_error"}})), (503, "oops"),
                                                  (429, json.dumps({"error": "slow_down"}))]},
                             "ops": [["access_token", False], ["access_token", False], ["access_token", False]]},
        "token-bad-json": {"files": {"auth.json": store_file()}, "routes": {tokpath: [(200, "not json")]},
                           "ops": [["access_token", False]]},
        "token-empty-body": {"files": {"auth.json": store_file()}, "routes": {tokpath: [(200, "  ")]},
                             "ops": [["access_token", False]]},
        "token-incomplete": {"files": {"auth.json": store_file()},
                             "routes": {tokpath: [(200, json.dumps({"access_token": "a", "expires_in": 5}))]},
                             "ops": [["access_token", False]]},
        "logout-ok": {"files": {"auth.json": store_file()}, "routes": {disco: [rev], "/revoke": [(200, "")]},
                      "ops": [["logout"], ["has_login"], ["logout"]]},
        "logout-4xx": {"files": {"auth.json": store_file()}, "routes": {disco: [rev], "/revoke": [(400, "{}")]},
                       "ops": [["logout"]]},
        "logout-5xx-then-ok": {"files": {"auth.json": store_file()},
                               "routes": {disco: [rev], "/revoke": [(500, "{}"), (502, "{}"), (200, "{}")]}, "ops": [["logout"]]},
        "logout-5xx-forever": {"files": {"auth.json": store_file()}, "routes": {disco: [rev], "/revoke": [(500, "{}")]},
                               "ops": [["logout"]]},
        "logout-no-endpoint": {"files": {"auth.json": store_file()}, "routes": {disco: [(200, "{}")]}, "ops": [["logout"]]},
        "logout-discovery-404": {"files": {"auth.json": store_file()}, "ops": [["logout"]]},
        "models-plan": {"routes": {"/m/models": [(200, json.dumps({"models": [
            {"slug": "gpt-a", "display_name": "GPT A", "visibility": "list"}, {"slug": "hid", "visibility": "hide"},
            {"slug": "gpt-b"}, {"display_name": "noslug"}, {"slug": "gpt-c", "display_name": ""}]}))]},
            "ops": [["list_models", "tok", "/m"]]},
        "models-api": {"routes": {"/m/models": [(200, json.dumps({"data": [{"id": "a"}, {"id": ""}, {"x": 1}, {"id": "b"}]}))]},
                       "ops": [["list_models", "tok", "/m/"]]},
        "models-empty": {"routes": {"/m/models": [(200, "{}")]}, "ops": [["list_models", "tok", "/m"]]},
        "models-error": {"routes": {"/m/models": [(500, "x")]}, "ops": [["list_models", "tok", "/m"]]},
    }
    # google-auth's authorized_user credentials always refresh at oauth2.googleapis.com (they ignore token_uri), so no
    # vector can run the refresh offline; internal/auth/google_test.go covers the refresh against a local endpoint.
    gfile = {"type": "authorized_user", "client_id": "gc", "client_secret": "gs", "refresh_token": "gr",
             "token_uri": "{BASE}/gtoken"}

    gcfg = {"CLOUDSDK_CONFIG": "{HOME}/gcloud"}
    scenarios.update({
        "google-problem-none": {"env": gcfg, "ops": [["google_problem"], ["google_file"]]},
        "google-problem-adc": {"env": gcfg, "files": {"gcloud/application_default_credentials.json": json.dumps(gfile)},
                               "ops": [["google_problem"], ["google_file"]]},
        "google-problem-named-missing": {"env": {"GOOGLE_APPLICATION_CREDENTIALS": "{HOME}/nope.json", **gcfg},
                                         "ops": [["google_problem"], ["google_file"]]},
        "google-problem-named-ok": {"env": {"GOOGLE_APPLICATION_CREDENTIALS": "{HOME}/sa.json", **gcfg},
                                    "files": {"sa.json": "{}"}, "ops": [["google_problem"], ["google_file"]]},
        "google-token-none": {"env": gcfg, "ops": [["google_token", False]]},
    })
    for name, sc in scenarios.items():
        add("scenario", name, [sc], scenario(auth, sc))

    login_cases = {
        "first": {"opts": {}}, "first-new-account": {"opts": {"new_account": True}},
        "reauth": {"files": {"auth.json": store_file(), "host_id": "urn:uuid:host-1\n"},
                   "opts": {"callbacks": [{"code": "CODE"}]}},
        "reauth-same-client-echoed": {"files": {"auth.json": store_file()},
                                      "opts": {"callbacks": [{"code": "CODE", "client_id": "client-1"}]}},
        "reauth-other-client": {"files": {"auth.json": store_file()},
                                "opts": {"callbacks": [{"code": "CODE", "client_id": "client-9"}]}},
        "reauth-other-subject": {"files": {"auth.json": store_file()}, "opts": {"sub": "user-2", "callbacks": [{"code": "C"}]}},
        "reauth-no-email": {"files": {"auth.json": store_file({k: v for k, v in acct.items() if k != "email"})},
                            "opts": {"callbacks": [{"code": "C"}]}},
        "new-account-other-subject": {"files": {"auth.json": store_file()},
                                      "opts": {"new_account": True, "sub": "user-2"}},
        "no-client-id": {"opts": {"callbacks": [{"code": "CODE"}]}},
        "dynamic-client-id": {"opts": {"callbacks": [{"code": "CODE", "client_id": "dynamic_agent_client"}]}},
        "callback-error": {"opts": {"callbacks": [{"error": "access_denied"}]}},
        "callback-no-code": {"opts": {"callbacks": [{"client_id": "client-issued-1"}]}},
        "callback-wrong-state-then-good": {"opts": {"callbacks": [{"code": "X", "good_state": False},
                                                                 {"code": "CODE", "client_id": "client-issued-1"}]}},
        "token-400": {"opts": {"token_status": 400, "token_body": json.dumps({"error": "invalid_request"})}},
        "token-400-nested": {"opts": {"token_status": 400, "token_body": json.dumps({"error": {"code": "bad_code"}})}},
        "token-500-text": {"opts": {"token_status": 500, "token_body": "boom"}},
        "no-id-token": {"opts": {"no_id_token": True}},
        "id-nonce-wrong": {"opts": {"nonce": "other"}}, "id-aud-wrong": {"opts": {"aud": "other"}},
        "id-iss-wrong": {"opts": {"iss": "https://evil.example"}}, "id-expired": {"opts": {"exp": 1}},
        "id-no-sub": {"opts": {"sub": ""}}, "scope-without-plan": {"opts": {"scope": "openid"}},
        "base-slash": {"opts": {}, "base_slash": True},
    }
    for name, lc in login_cases.items():
        sc = {**lc, "ops": [["login", lc["opts"]]]}
        add("scenario", "login-" + name, [sc], scenario(auth, sc))
    return cases
