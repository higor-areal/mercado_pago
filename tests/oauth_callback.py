"""Recebe os códigos de autorização OAuth em uma redirect URI local.

Os códigos ficam só na memória. Cada link tem um `state` próprio, conferido no retorno.
"""
import base64
import hashlib
import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import uuid4

TIMEOUT = 600  # O código de autorização vale 10 minutos.


def pkce_pair():
    verifier = secrets.token_urlsafe(64)[:96]  # 43 a 128 caracteres.
    digest = hashlib.sha256(verifier.encode()).digest()
    return verifier, base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def capture_codes(oauth, client_id, redirect, pkce=False):
    """Devolve ((code, code_verifier ou None) do Python, idem do Rust)."""
    target = urlsplit(redirect)
    if target.hostname not in ("localhost", "127.0.0.1") or not target.port:
        raise SystemExit("--browser exige redirect URI local com porta, ex.: http://localhost:3000/cb")
    states = {str(uuid4()): name for name in ("Python", "Rust")}
    verifiers = {name: pkce_pair() if pkce else None for name in states.values()}
    codes = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlsplit(self.path)
            query = {key: values[0] for key, values in parse_qs(url.query).items()}
            name = states.get(query.get("state"))
            if url.path != target.path or not name or not query.get("code"):
                self.answer(400, "Retorno inválido: state ou code ausente.")
                return
            codes[name] = query["code"]
            print(f"Código {name} recebido.", flush=True)
            self.answer(200, f"Código {name} recebido. Pode fechar esta aba.")

        def answer(self, status, text):
            data = f"<!DOCTYPE html><meta charset='utf-8'><p>{text}</p>".encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_args):
            pass

    with HTTPServer(("127.0.0.1", target.port), Handler) as server:
        deadline = time.monotonic() + TIMEOUT
        for state, name in states.items():
            url = oauth.get_authorization_url(client_id, redirect, state)
            if verifiers[name]:
                url += "&" + urlencode({"code_challenge": verifiers[name][1],
                                        "code_challenge_method": "S256"})
            print(f"Autorize com a conta de teste vendedora ({name}): {url}", flush=True)
        while len(codes) < 2:
            server.timeout = deadline - time.monotonic()
            if server.timeout <= 0:
                raise SystemExit("Tempo esgotado esperando a autorização.")
            server.handle_request()
    return tuple((codes[name], verifiers[name] and verifiers[name][0])
                 for name in ("Python", "Rust"))
