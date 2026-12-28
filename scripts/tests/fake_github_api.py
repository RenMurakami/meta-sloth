"""The part of GitHub's API that starts a workflow and knows the checks, in the test process.

https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event
https://docs.github.com/en/rest/checks/runs#list-check-runs-for-a-git-reference
"""

import json
import re
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FAKE_PASSWORD = "made-up"
INPUT_LIMIT = 65_535


class FakeGithubApi(ThreadingHTTPServer):
    """Knows the repository o/ws.

    runs: what was started, one (workflow file, inputs) each.
    checks: the results of the quick check of any commit, one for each time it ran: None
    (it still runs), "success" or "failure".  asked: how often they were read.
    problem: what every request gets instead of an answer (an HTTP status, or 0 for a
    connection that breaks).
    """

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _Handler)
        self.url = f"http://127.0.0.1:{self.server_port}"
        self.runs, self.problem = [], None
        self.checks, self.asked = ["success"], 0
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def stop(self):
        self.shutdown()
        self.server_close()


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.server.problem == 0:
            return
        status = self.server.problem or self._start(json.loads(body))
        number = len(self.server.runs)
        page = f"https://github.com/o/ws/actions/runs/{number}"
        self._answer(status, {"workflow_run_id": number, "html_url": page})

    def _answer(self, status, values):
        text = json.dumps(values if status == 200 else {"message": "no"}).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text)

    def do_GET(self):
        self.server.asked += 1
        if self.server.problem == 0:
            return
        url = urllib.parse.urlsplit(self.path)
        known = (re.fullmatch(r"/repos/o/ws/commits/[0-9a-f]{40}/check-runs", url.path)
                 and urllib.parse.parse_qs(url.query) == {"check_name": ["1. Quick check"]})
        status = (self.server.problem or (200 if known else 404)
                  if self.headers["Authorization"] == f"Bearer {FAKE_PASSWORD}" else 401)
        self._answer(status, {"check_runs": [
            {"status": "completed" if result else "in_progress", "conclusion": result}
            for result in self.server.checks]})

    def _start(self, request):
        if self.headers["Authorization"] != f"Bearer {FAKE_PASSWORD}":
            return 401
        path = re.fullmatch(r"/repos/o/ws/actions/workflows/([\w-]+\.yml)/dispatches", self.path)
        if not path:
            return 404
        if request["ref"] != "main" or len(json.dumps(request["inputs"])) > INPUT_LIMIT:
            return 422
        self.server.runs.append((path[1], request["inputs"]))
        return 200
