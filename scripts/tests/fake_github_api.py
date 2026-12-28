"""The part of GitHub's API that starts a workflow, in the test process.

https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event
"""

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FAKE_PASSWORD = "made-up"
INPUT_LIMIT = 65_535


class FakeGithubApi(ThreadingHTTPServer):
    """Knows the repository o/ws.

    runs: what was started, one (workflow file, inputs) each.
    problem: what every request gets instead of an answer (an HTTP status, or 0 for a
    connection that breaks).
    """

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _Handler)
        self.url = f"http://127.0.0.1:{self.server_port}"
        self.runs, self.problem = [], None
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
        text = json.dumps({"workflow_run_id": number, "html_url": page} if status == 200
                          else {"message": "no"}).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text)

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
