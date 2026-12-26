"""Talk to q.e.d.'s MCP server for a site (maps.mittenin.at) from the shell.

    python3 -I scripts/tools/qed_mcp.py SITE TOOL '{"arg": "value"}'   one tool call, prints its answer
    python3 -I scripts/tools/qed_mcp.py SITE edit PAGE_FILE EDITS.json   read_page, replace, write_page
    python3 -I scripts/tools/qed_mcp.py SITE put PAGE_FILE LOCAL_FILE    the whole page anew (a new one, or a draft translation)

EDITS.json is a list of [old, new] pairs; each old text must occur exactly once in the page
as it is now (read from qed, so changes made in the app meanwhile are kept), else nothing is
written. Tools: call `guide` first; `import_file` (library media or assets), `build_site`,
`save_version` (a short note in German). Publishing is Stefan's, in the app."""
import json
import re
import shutil
import subprocess
import sys


class Client:
    def __init__(self, site):
        qed = shutil.which("qed") or sys.exit("qed isn't installed (not found on the PATH)")  # NixOS has no /usr/bin/qed
        self.p = subprocess.Popen([qed, "mcp", site], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, text=True, encoding="utf-8")
        self.n = 0
        self.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                    "clientInfo": {"name": "bimbambus", "version": "1"}})
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def send(self, msg):
        self.p.stdin.write(json.dumps(msg) + "\n")
        self.p.stdin.flush()

    def request(self, method, params):
        self.n += 1
        self.send({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params})
        while True:
            line = self.p.stdout.readline()
            if not line:
                sys.exit("the server closed")
            msg = json.loads(line)
            if msg.get("id") == self.n:
                if "error" in msg:
                    sys.exit(f"error: {msg['error']}")
                return msg["result"]

    def call(self, tool, args):
        res = self.request("tools/call", {"name": tool, "arguments": args})
        out = "\n".join(c.get("text", "") for c in res.get("content", []))
        if res.get("isError"):
            sys.exit(f"{tool} refused: {out}")
        return out


def main():
    site, tool, *rest = sys.argv[1:]
    c = Client(site)
    if tool == "edit":
        page, edits = rest
        got = c.call("read_page", {"file": page})
        stamp = re.match(r"stamp: (\S+)\n\n", got)
        text = got[stamp.end():]
        for old, new in json.load(open(edits, encoding="utf-8")):
            if text.count(old) != 1:
                sys.exit(f"{page}: found {text.count(old)} times, nothing written: {old[:60]!r}")
            text = text.replace(old, new)
        print(c.call("write_page", {"file": page, "text": text, "stamp": stamp.group(1)}))
    elif tool == "put":
        page, local = rest
        stamp = re.match(r"stamp: (\S+)", c.call("read_page", {"file": page})).group(1)
        print(c.call("write_page", {"file": page, "text": open(local, encoding="utf-8").read(), "stamp": stamp}))
    else:
        print(c.call(tool, json.loads(rest[0]) if rest else {}))


main()
