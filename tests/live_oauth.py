"""Compara o OAuth dos SDKs Python e Rust diretamente no Mercado Pago.

Modos: --client-credentials (padrão), --url, --exchange, --browser e --refresh.
--browser escuta na redirect URI local e troca os códigos assim que chegam.
Tokens nunca são impressos. O refresh token mais recente fica em .oauth_state.json.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

from dotenv import dotenv_values
import mercadopago

from live_parity import report
from oauth_callback import capture_codes

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".oauth_state.json"
PUBLIC_FIELDS = ("token_type", "scope", "expires_in", "user_id", "live_mode")
SECRET_FIELDS = ("access_token", "refresh_token", "public_key")


def rust(mode, token, **env):
    run = subprocess.run(
        ["cargo", "run", "--quiet", "--locked", "--example", "live_parity", "--", mode],
        cwd=ROOT, check=True, text=True, capture_output=True, timeout=90,
        env={**os.environ, "MP_TEST_ACCESS_TOKEN": token, "MP_PARITY_KEY": str(uuid4()), **env},
    )
    return json.loads(run.stdout)


def show(name, fields):
    shown = {**fields, "scope": f"<{len(str(fields['scope'] or '').split())} itens>"}
    print(name, " ".join(f"{key}={value}" for key, value in shown.items()))


def summary(result):
    body = result["response"] if isinstance(result["response"], dict) else {}
    fields = {name: body.get(name) for name in PUBLIC_FIELDS}
    fields.update({f"has_{name}": bool(body.get(name)) for name in SECRET_FIELDS})
    return fields


def token_pair(label, grant_python, grant_rust, token):
    python = mercadopago.SDK(token).oauth()
    py = (python.refresh if grant_python["grant_type"] == "refresh_token"
          else python.create)(grant_python)
    report("Python", f"POST /oauth/token ({label})", py)
    rs = rust("oauth", token, MP_PARITY_GRANT=json.dumps(grant_rust))
    report("Rust", f"POST /oauth/token ({label})", rs)
    if py["status"] != rs["status"] or not 200 <= py["status"] < 300:
        same = py == rs
        print("Mesma resposta de erro." if same else "Divergência de status ou de erro.")
        raise SystemExit(2 if same else 1)
    fields = [summary(py), summary(rs)]
    for name, item in zip(("Python", "Rust"), fields):
        show(name, item)
    if fields[0] != fields[1]:
        print("Divergência nos campos do token.")
        raise SystemExit(1)
    return py["response"], rs["response"]


def check_access(issued):
    """Consulta Orders com o token emitido para cada SDK, nos dois SDKs."""
    code = 0
    for access in issued:
        os.environ["MP_TEST_ACCESS_TOKEN"] = access
        code = max(code, subprocess.run(
            [str(ROOT / ".venv/bin/python"), str(ROOT / "tests/live_parity.py")], cwd=ROOT,
            env={**os.environ, "MP_IDEMPOTENCY_KEY": ""}).returncode)
    return code


def save_refresh(body):
    if body.get("refresh_token"):
        STATE.touch(mode=0o600)
        STATE.write_text(json.dumps({"refresh_token": body["refresh_token"]}))
        print(f"Refresh token mais recente salvo em {STATE.name}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    for mode in ("client-credentials", "url", "exchange", "browser", "refresh"):
        modes.add_argument(f"--{mode}", action="store_const", const=mode, dest="mode")
    parser.add_argument("--pkce", action="store_true", help="PKCE S256 no modo --browser")
    args = parser.parse_args()
    mode = args.mode or "client-credentials"
    sys.stdout.reconfigure(line_buffering=True)
    config = {**dotenv_values(ROOT / ".env"), **os.environ}

    def require(name):
        if not config.get(name):
            parser.error(f"Preencha {name} no .env para {mode}.")
        return config[name]

    client = {"client_id": require("MP_OAUTH_CLIENT_ID")}
    if mode == "url":
        redirect = require("MP_OAUTH_REDIRECT_URI")
        oauth = mercadopago.SDK(require("MP_TEST_ACCESS_TOKEN")).oauth()
        for name in ("Python", "Rust"):
            url = oauth.get_authorization_url(client["client_id"], redirect, str(uuid4()))
            print(f"Autorização para o código {name}: {url}")
        return 0
    client["client_secret"] = require("MP_OAUTH_CLIENT_SECRET")
    token = require("MP_TEST_ACCESS_TOKEN")
    subprocess.run(["cargo", "build", "--quiet", "--locked", "--example", "live_parity"],
                   cwd=ROOT, check=True)

    if mode == "client-credentials":
        grant = {"grant_type": "client_credentials", **client}
        grants = (grant, grant)
    elif mode in ("exchange", "browser"):
        redirect = require("MP_OAUTH_REDIRECT_URI")
        if mode == "browser":
            codes = capture_codes(mercadopago.SDK(token).oauth(), client["client_id"], redirect,
                                  args.pkce)
        else:
            codes = ((require("MP_OAUTH_CODE_PYTHON"), None), (require("MP_OAUTH_CODE_RUST"), None))
        # test_token=true pede credenciais de sandbox, como orienta a documentação.
        grants = tuple({"grant_type": "authorization_code", **client, "code": code,
                        "redirect_uri": redirect, "test_token": "true",
                        **({"code_verifier": verifier} if verifier else {})}
                       for code, verifier in codes)
    else:
        if not STATE.exists():
            parser.error("Rode --exchange antes de --refresh.")
        grant = {"grant_type": "refresh_token", **client,
                 "refresh_token": json.loads(STATE.read_text())["refresh_token"]}
        # Rotação: o Rust renova com o refresh token que o Python acabou de receber.
        python = mercadopago.SDK(token).oauth().refresh(grant)
        report("Python", "POST /oauth/token (refresh)", python)
        if python["status"] != 200:
            return 2
        save_refresh(python["response"])
        rotated = {**grant, "refresh_token": python["response"]["refresh_token"]}
        rs = rust("oauth", token, MP_PARITY_GRANT=json.dumps(rotated))
        report("Rust", "POST /oauth/token (refresh)", rs)
        fields = [summary(python), summary(rs)]
        for name, item in zip(("Python", "Rust"), fields):
            show(name, item)
        if rs["status"] != 200 or fields[0] != fields[1]:
            print("Divergência na renovação.")
            return 1
        save_refresh(rs["response"])
        return check_access((python["response"]["access_token"], rs["response"]["access_token"]))

    py, rs = token_pair(mode, *grants, token)
    save_refresh(rs if rs.get("refresh_token") else py)
    print("Campos do token iguais nos dois SDKs. Testando acesso com os tokens emitidos:")
    return check_access((py["access_token"], rs["access_token"]))


if __name__ == "__main__":
    raise SystemExit(main())
