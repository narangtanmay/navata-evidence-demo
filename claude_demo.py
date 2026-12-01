"""Serve the evidence prototype and call headless Claude for one synthetic memo."""
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1"
PORT = 8768

MEMO_SCHEMA = {
    "type": "object",
    "properties": {"amount": {"type": ["integer", "null"]},
                   "evidence": {"type": ["string", "null"]}},
    "required": ["amount", "evidence"],
    "additionalProperties": False,
}


def write_memo():
    command = shutil.which("claude")
    if command is None:
        raise RuntimeError("Claude Code is unavailable on this computer.")
    fixture = json.loads((ROOT / "claude_fixture.json").read_text())
    fixture["evidence_id"] = "INCOME-01"
    prompt = (
        "Write the income field of a mortgage memo for this synthetic demo case. "
        "Apply the supplied public policy to the original payslip and deposit rows. "
        "Return the eligible salary deposits for this pay period as integer euro cents "
        "in amount, and the supplied evidence ID in evidence. Use null for an "
        "unresolved amount or missing evidence. This is one check, not a lending decision.\n"
        + json.dumps(fixture, ensure_ascii=False)
    )
    with TemporaryDirectory(prefix="dfc-claude-") as workdir:
        try:
            result = subprocess.run(
                [command, "-p", "--model", "opus", "--effort", "medium",
                 "--tools", "", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}',
                 "--no-session-persistence", "--output-format", "json",
                 "--json-schema", json.dumps(MEMO_SCHEMA)],
                input=prompt, text=True, capture_output=True, cwd=workdir, timeout=85,
            )
        except subprocess.TimeoutExpired as error:
            raise RuntimeError("The request timed out.") from error
    combined = result.stdout + result.stderr
    if "limit" in combined.lower() and ("resets" in combined.lower() or result.returncode):
        raise RuntimeError("The Claude account has reached its usage limit. The simulated cases remain available.")
    if result.returncode:
        raise RuntimeError("The Claude request failed. Check the Claude Code login before retrying.")
    try:
        memo = json.loads(result.stdout)["structured_output"]
        if not isinstance(memo, dict) or set(memo) != {"amount", "evidence"}:
            raise ValueError("wrong shape")
        if memo["amount"] is not None and type(memo["amount"]) is not int:
            raise ValueError("wrong amount type")
        if memo["evidence"] is not None and not isinstance(memo["evidence"], str):
            raise ValueError("wrong evidence type")
    except (KeyError, TypeError, ValueError) as error:
        raise RuntimeError("Claude returned no usable structured memo.") from error
    return memo


class DemoHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def send_json(self, status, content):
        encoded = json.dumps(content).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_POST(self):
        if self.path != "/api/claude":
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Unknown route."})
        elif self.headers.get("Origin") != f"http://{HOST}:{PORT}":
            self.send_json(HTTPStatus.FORBIDDEN, {"error": "Open the demo at its loopback address."})
        else:
            try:
                memo = write_memo()
            except RuntimeError as error:
                self.send_json(HTTPStatus.BAD_GATEWAY, {"error": str(error)})
            else:
                self.send_json(HTTPStatus.OK, {"memo": memo})


if __name__ == "__main__":
    address = f"http://{HOST}:{PORT}/"
    with ThreadingHTTPServer((HOST, PORT), DemoHandler) as server:
        print(address, flush=True)
        server.serve_forever()
