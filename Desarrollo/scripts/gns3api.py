"""Cliente mínimo de la API REST v2 de GNS3 (SPEC §12.2). Solo biblioteca estándar.

Lee host, puerto y credenciales de ~/.config/GNS3/2.2/gns3_server.conf.
Uso como módulo:  from gns3api import GNS3;  g = GNS3();  g.get("/version")
Uso en terminal:  python3 gns3api.py GET /version
                  python3 gns3api.py POST /projects '{"name": "x"}'
"""
import base64
import configparser
import json
import os
import sys
import urllib.error
import urllib.request

CONF = os.path.expanduser("~/.config/GNS3/2.2/gns3_server.conf")


class GNS3Error(RuntimeError):
    pass


class GNS3:
    def __init__(self, conf=CONF):
        cp = configparser.ConfigParser()
        cp.read(conf)
        s = cp["Server"]
        self.base = "http://%s:%s/v2" % (s.get("host", "127.0.0.1"), s.get("port", "3080"))
        self.headers = {"Content-Type": "application/json"}
        if s.getboolean("auth", False):
            tok = base64.b64encode(("%s:%s" % (s["user"], s["password"])).encode()).decode()
            self.headers["Authorization"] = "Basic " + tok

    def request(self, method, path, body=None, timeout=120):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=self.headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:
            raise GNS3Error("%s %s -> %s %s" % (method, path, e.code, e.read().decode(errors="replace")))
        if not raw:
            return None
        try:
            return json.loads(raw)
        except ValueError:
            return raw.decode(errors="replace")

    def get(self, path):
        return self.request("GET", path)

    def post(self, path, body=None, timeout=120):
        return self.request("POST", path, {} if body is None else body, timeout)

    def put(self, path, body):
        return self.request("PUT", path, body)

    def delete(self, path):
        return self.request("DELETE", path)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    body = json.loads(sys.argv[3]) if len(sys.argv) > 3 else None
    out = GNS3().request(sys.argv[1].upper(), sys.argv[2], body)
    print(json.dumps(out, indent=2, ensure_ascii=False) if not isinstance(out, str) else out)
