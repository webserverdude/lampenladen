"""Helpers for tests against real containers.

Each configuration runs as its own Compose project on its own port, so the
tests never touch a running demo.
"""

import concurrent.futures
import http.client
import json
import os
import pathlib
import subprocess
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = {"LISTEN_ADDR": "127.0.0.1", "ACL_ENABLED": "false", "ACL_ALLOW": "", "TRUSTED_WAF_ADDRS": ""}


class Stack:
    def __init__(self, name, **settings):
        self.project = f"lampenladen-test-{name}"
        self.settings = {**BASE, **settings}

    def compose(self, *args):
        env = {**os.environ, **self.settings, "COMPOSE_PROJECT_NAME": self.project}
        return subprocess.run(["docker", "compose", *args], cwd=ROOT, env=env, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)

    def request(self, method, path, body=None, headers=None):
        """Returns an object with status, headers, data (bytes) and json."""
        connection = http.client.HTTPConnection(self.settings["LISTEN_ADDR"], int(self.settings["LISTEN_PORT"]),
                                                timeout=15)
        headers = dict(headers or {})
        if body is not None:
            headers.setdefault("Content-Type", "application/json")
            body = json.dumps(body)
        try:
            connection.request(method, path, body, headers)
            response = connection.getresponse()
            data = response.read()
        finally:
            connection.close()
        is_json = response.headers.get("Content-Type", "").startswith("application/json")
        return types.SimpleNamespace(status=response.status, headers=response.headers, data=data,
                                     json=json.loads(data) if is_json else None)

    def client(self, email=None, password=None):
        client = Client(self)
        if email:
            response = client.post("/api/login", {"email": email, "password": password})
            assert response.status == 200, response.data
        return client


class Client:
    """A visitor who keeps the session cookie."""

    def __init__(self, stack):
        self.stack = stack
        self.cookie = None

    def request(self, method, path, body=None, headers=None):
        headers = dict(headers or {})
        if self.cookie:
            headers["Cookie"] = self.cookie
        response = self.stack.request(method, path, body, headers)
        if "Set-Cookie" in response.headers:
            self.cookie = response.headers["Set-Cookie"].split(";")[0]
        return response

    def get(self, path):
        return self.request("GET", path)

    def post(self, path, body):
        return self.request("POST", path, body)


def start_all(stacks):
    """Build if needed, start all stacks in parallel, remove them afterwards."""
    stacks = list(stacks)

    def for_all(*args):
        with concurrent.futures.ThreadPoolExecutor() as pool:
            return list(pool.map(lambda stack: stack.compose(*args), stacks))

    unittest.addModuleCleanup(for_all, "down", "--volumes", "--timeout", "2")
    results = [] if os.environ.get("LAMPENLADEN_IMAGES_BUILT") else [stacks[0].compose("build")]
    results += for_all("up", "--detach", "--wait")
    for result in results:
        if result.returncode:
            raise RuntimeError(result.stdout)
