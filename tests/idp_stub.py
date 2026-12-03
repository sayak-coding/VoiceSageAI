"""A stand-in OpenID identity provider for tests (discovery, keys, auto-approving /authorize, token endpoint)."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

CLIENT = "voicesage"


class Idp:
    """Just enough of an OpenID provider: discovery, keys, and a token endpoint that returns what the test arranged."""

    def __init__(self):
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.codes: dict[str, dict] = {}
        idp = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, obj):
                b = json.dumps(obj).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                base = idp.url
                if self.path.startswith(
                    "/authorize"
                ):  # a stand-in that approves at once, as a signed-in browser session would
                    q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
                    code = idp.code_for(self.path, email=idp.auto_email)
                    self.send_response(302)
                    self.send_header("Location", f"{q['redirect_uri']}?code={code}&state={q['state']}")
                    self.end_headers()
                elif self.path.endswith("openid-configuration"):
                    self._send(
                        {
                            "issuer": idp.issuer_claimed or base,
                            "authorization_endpoint": base + "/authorize",
                            "token_endpoint": base + "/token",
                            "jwks_uri": base + "/jwks",
                        }
                    )
                elif self.path == "/jwks":
                    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(idp.key.public_key()))
                    self._send({"keys": [{**jwk, "kid": "k1", "use": "sig", "alg": "RS256"}]})
                else:
                    self.send_response(404)
                    self.end_headers()

            def do_POST(self):
                form = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
                rec = idp.codes.get(form["code"][0])
                if not rec or rec["challenge"] != _challenge(form["code_verifier"][0]):
                    self.send_response(400)
                    self.end_headers()
                    return
                self._send({"id_token": rec["id_token"], "token_type": "Bearer"})

        self.srv = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_port}"
        self.issuer_claimed = None
        self.auto_email = "maya@example.com"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def code_for(self, auth_url: str, email="maya@example.com", **over) -> str:
        q = {k: v[0] for k, v in parse_qs(urlparse(auth_url).query).items()}
        now = int(time.time())
        claims = {
            "iss": self.url,
            "aud": CLIENT,
            "sub": "123",
            "iat": now,
            "exp": now + 300,
            "nonce": q["nonce"],
            "email": email,
            "email_verified": True,
        }
        claims.update(over)
        code = f"code{len(self.codes)}"
        self.codes[code] = {
            "id_token": jwt.encode(claims, self.key, algorithm="RS256", headers={"kid": "k1"}),
            "challenge": q["code_challenge"],
        }
        return code


def _challenge(verifier: str) -> str:
    import base64
    import hashlib

    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
