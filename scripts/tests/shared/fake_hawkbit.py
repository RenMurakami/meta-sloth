"""hawkBit in the test process.  Its answers have the form of the real ones (version 1.2.2)."""

import base64
import hashlib
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

FAKE_LOGIN = "sloth", "made-up"


class FakeHawkbit(ThreadingHTTPServer):
    """Knows one target, sloth-01.

    problems: what the next requests get instead of an answer (an HTTP status, or
    0 for a connection that breaks).  board: what the board reports, one
    (status, message) each time somebody asks for the state of its update.
    """

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _Handler)
        self.url = f"http://127.0.0.1:{self.server_port}"
        self.modules, self.sets, self.files = [], [], {}
        self.assigned, self.actions, self.board = [], [], []
        self.problems, self.uploads = [], 0
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def assign(self, distribution_set, targets):
        """As hawkBit does it: a new action, which cancels the one before if that is open."""
        last = self.actions[-1] if self.actions else {"set": None, "status": None}
        if last["set"] == distribution_set and last["status"] != "error":
            return False
        if last["status"] in ("running", "retrieved"):
            last.update(type="cancel", status="canceling")
        self.assigned.append([distribution_set, targets])
        self.actions.append({"id": len(self.actions) + 1, "set": distribution_set,
                             "type": "update", "status": "running"})
        return True

    def stop(self):
        self.shutdown()
        self.server_close()


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def _handle(self, method):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        login = "Basic " + base64.b64encode(":".join(FAKE_LOGIN).encode()).decode()
        if self.server.problems:
            status = self.server.problems.pop(0)
            if not status:
                return
            answer = {}
        elif self.headers["Authorization"] != login:
            status, answer = 401, None
        else:
            status, answer = self._answer(method, unquote(self.path), body)
        text = b"" if answer is None else json.dumps(answer).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text)

    def _answer(self, method, path, body):
        hawkbit = self.server
        path = path.removeprefix("/rest/v1/")
        for name, items in (("softwaremodules", hawkbit.modules),
                            ("distributionsets", hawkbit.sets)):
            if path == name and method == "POST":
                items.append({"id": len(items) + 1, **json.loads(body)[0]})
                return 201, [items[-1]]
            if match := re.fullmatch(name + r"\?q=name==(.*);version==(.*)", path):
                return 200, {"content": [item for item in items if
                                         (item["name"], item["version"]) == match.groups()]}
        if match := re.fullmatch(r"softwaremodules/(\d+)/artifacts(\?sha256sum=(.*))?", path):
            files = hawkbit.files.setdefault(int(match[1]), [])
            if method == "GET":
                return 200, files
            hawkbit.uploads += 1
            head, content = body.split(b"\r\n\r\n", 1)
            sha256 = hashlib.sha256(content[:content.rindex(b"\r\n--")]).hexdigest()
            if sha256 != match[3]:
                return 400, {"message": "wrong checksum"}
            files.append({"providedFilename": re.search(rb'filename="(.*?)"', head)[1].decode(),
                          "hashes": {"sha256": sha256}})
            return 201, files[-1]
        if path == "targets/sloth-01":
            return 200, {"controllerId": "sloth-01", "securityToken": "a secret"}
        if match := re.fullmatch(r"distributionsets/(\d+)/assignedTargets", path):
            is_new = hawkbit.assign(int(match[1]), json.loads(body))
            return 200, {"assigned": int(is_new), "alreadyAssigned": int(not is_new)}
        if match := re.fullmatch(r"targets/sloth-01/actions\?sort=id:DESC&limit=1"
                                 r"(&q=distributionset.id==(\d+))?", path):
            if match[1] and hawkbit.board:
                hawkbit.actions[-1].update(zip(("status", "message"), hawkbit.board.pop(0)))
            found = [a for a in hawkbit.actions if match[2] in (None, str(a["set"]))]
            return 200, {"content": found[-1:]}
        if match := re.fullmatch(r"targets/sloth-01/actions/(\d+)/status\?.*", path):
            message = hawkbit.actions[int(match[1]) - 1]["message"]
            return 200, {"content": [{"type": "error", "messages": [message]}]}
        return 404, {"message": "not found", "securityToken": "a secret"}
