"""Compara o SDK Rust com a revisão fixada do SDK Python via HTTP local."""
import json
import os
from pathlib import Path
import subprocess
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from urllib.parse import parse_qsl, urlsplit

import mercadopago

ROOT = Path(__file__).resolve().parents[1]
ORDER_ID = "ORDTEST1"
PAYMENT_ID = "PAYTEST1"
TOKEN = "TEST-parity"
KEY = "parity-001"


class Handler(BaseHTTPRequestHandler):
    def handle_request(self):
        url = urlsplit(self.path)
        size = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(size)
        body = json.loads(raw) if size else None
        # O Python gera uma chave aleatória inclusive em GET e OAuth.
        key = self.headers.get("X-Idempotency-Key")
        self.server.calls.append({
            "method": self.command,
            "path": url.path,
            "query": dict(parse_qsl(url.query)),
            "authorization": self.headers.get("Authorization"),
            "idempotency": key if self.headers.get("X-Test-Token") else None,
            "test_token": self.headers.get("X-Test-Token"),
            "content_type": self.headers.get("Content-Type") if body is not None else None,
            "body": body,
            # A API compara os bytes do corpo ao repetir uma chave de idempotência.
            "raw_body": raw.decode("latin-1"),
        })

        status, result = 200, {"id": ORDER_ID, "status": "processed"}
        if url.path.endswith("/missing"):
            status, result = 404, {"errors": [{"code": "order_not_found"}]}
        elif self.command == "DELETE":
            status, result = 204, None
        elif url.path == "/oauth/token":
            result = {"access_token": "fake-access", "refresh_token": "fake-refresh"}
        elif self.command == "POST" and url.path == "/v1/orders":
            status = 201
            method = body["transactions"]["payments"][0]["payment_method"].copy()
            method.pop("token", None)
            if method["id"] == "pix":
                method.update(qr_code="pix-fixture", qr_code_base64="cGl4", ticket_url="https://example.com/pix")
                result.update(status="action_required", status_detail="waiting_transfer")
            elif "online" in body.get("config", {}):
                method["transaction_security"] = {"url": "https://example.com/3ds"}
                result.update(status="action_required", status_detail="pending_challenge")
            result["transactions"] = {"payments": [{"payment_method": method}]}
            if "splits" in body:
                result["splits"] = body["splits"]
        elif self.command == "GET" and url.path == "/v1/orders":
            result = {"results": [{"id": ORDER_ID}], "paging": {"total": 1}}
        data = json.dumps(result).encode() if result is not None else b""
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PUT = do_DELETE = handle_request

    def log_message(self, *_args):
        pass


def order(payment_method, **extra):
    return {
        "type": "online", "processing_mode": "automatic", "external_reference": "cart-1",
        "total_amount": "10.00", "payer": {"email": "buyer@example.com"},
        "transactions": {"payments": [{"amount": "10.00", "payment_method": payment_method}]},
        **extra,
    }


def python_results(base):
    # SDK Python não expõe a URL base no construtor.
    from mercadopago.config import Config

    Config._Config__api_base_url = base
    sdk = mercadopago.SDK(TOKEN)
    orders = sdk.order()
    opts = mercadopago.config.RequestOptions(
        custom_headers={"X-Idempotency-Key": KEY, "X-Test-Token": "true"}
    )
    pix = {"id": "pix", "type": "bank_transfer"}
    credit = {"id": "master", "type": "credit_card", "token": "fake-card-token", "installments": 2}
    debit = {"id": "elo", "type": "debit_card", "token": "fake-card-token"}
    splits = [
        {"receiver_id": "123", "receiver_type": "owner", "amount": "60.00"},
        {"receiver_id": "fake-consent", "receiver_type": "partner", "amount": "40.00"},
    ]
    return [
        orders.create(order(pix), opts),
        orders.create(order(credit, config={"online": {"transaction_security": {
            "validation": "on_fraud_risk", "liability_shift": "required",
        }}}), opts),
        orders.create(order(debit), opts),
        orders.create(order(pix, config={"split_rules": {"amount_type": "percentage"}}, splits=splits), opts),
        orders.get(ORDER_ID),
        orders.search({"external_reference": "cart + 1"}),
        orders.create_transaction(ORDER_ID, {"payments": [{"amount": "10.00", "payment_method": pix}]}, opts),
        orders.update_transaction(ORDER_ID, PAYMENT_ID, {"amount": "8.00"}, opts),
        orders.delete_transaction(ORDER_ID, PAYMENT_ID, opts),
        orders.process(ORDER_ID, opts),
        orders.capture(ORDER_ID, opts),
        orders.cancel(ORDER_ID, opts),
        orders.refund(ORDER_ID, request_options=opts),
        orders.refund(ORDER_ID, {"transactions": [{"id": PAYMENT_ID, "amount": "2.00"}]}, opts),
        orders.refund(ORDER_ID, {"splits": [{"receiver_id": "fake-consent", "amount": "1.00"}]}, opts),
        orders.get("missing"),
        sdk.oauth().refresh({"grant_type": "refresh_token", "client_id": "123",
                             "client_secret": "fake-secret", "refresh_token": "fake-refresh"}),
    ]


def main():
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        server.calls = []
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            base = f"http://127.0.0.1:{server.server_port}"
            python = python_results(base)
            python_calls, server.calls = server.calls, []
            run = subprocess.run(
                ["cargo", "test", "--quiet", "--locked", "--test", "parity-driver"],
                cwd=ROOT, env={**os.environ, "MP_PARITY_BASE": base},
                check=True, text=True, stdout=subprocess.PIPE, timeout=240,
            )
            rust = json.loads(run.stdout)
            for index, (py_call, rs_call, py_result, rs_result) in enumerate(
                zip(python_calls, server.calls, python, rust, strict=True), start=1
            ):
                assert py_call == rs_call, (index, py_call, rs_call)
                assert py_result == rs_result, (index, py_result, rs_result)
            print(f"{len(rust)} cenários com paridade Rust/Python em requisição e resposta.")
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    main()
