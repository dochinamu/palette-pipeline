"""Fake HTTP session for offline tests: routes (method, path suffix) to canned JSON, records calls."""
import json


class FakeResp:
    def __init__(self, status, body):
        self.status_code = status
        self.ok = 200 <= status < 300
        self._body = body
        self.text = json.dumps(body)

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, routes):
        self.routes = routes          # list of (method, substring, status, body or callable(kw)->body)
        self.calls = []

    def request(self, method, url, **kw):
        self.calls.append((method, url, kw))
        for m, sub, status, body in self.routes:
            if m == method and sub in url:
                return FakeResp(status, body(kw) if callable(body) else body)
        return FakeResp(404, {"error": {"message": f"no fake route for {method} {url}"}})
