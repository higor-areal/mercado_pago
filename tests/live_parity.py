"""Compara os SDKs diretamente em api.mercadopago.com."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import subprocess
from uuid import uuid4

from dotenv import dotenv_values
import mercadopago
from mercadopago.errors.exceptions import MercadoPagoError
import requests
from requests import RequestException

ROOT = Path(__file__).resolve().parents[1]
CARD_MODES = ("credit", "debit", "3ds")
AMOUNT = "10.00"
# Cartões oficiais de teste; o titular define o cenário. Mesma abordagem da suíte
# de integração do SDK Python: POST /v1/card_tokens com o Access Token.
TEST_CARDS = {
    "credit": ("master", "5480832801033311", "APRO"),
    "debit": ("debelo", "5067766783888311", "APRO"),
    "3ds": ("master", "5480832801033311", "APRO-CHOK"),
}


def test_card_token(sdk, mode, public_key=None):
    """Com Public Key, usa o endpoint público chamado pelo SDK JavaScript."""
    method_id, number, holder = TEST_CARDS[mode]
    card = {
        "card_number": number, "security_code": "123",
        "expiration_month": "11", "expiration_year": "2030",
        "cardholder": {"name": holder, "identification": {"type": "CPF", "number": "12345678909"}},
    }
    if public_key:
        response = requests.post("https://api.mercadopago.com/v1/card_tokens", json=card,
                                 params={"public_key": public_key}, timeout=30)
        status, body = response.status_code, response.json()
    else:
        result = sdk.card_token().create(card)
        status, body = result["status"], result["response"]
    if status != 201:
        raise SystemExit(f"Tokenização do cartão de teste falhou com HTTP {status}.")
    return method_id, body["id"]


def search_window():
    end = datetime.now(timezone.utc).replace(microsecond=0)
    stamp = "%Y-%m-%dT%H:%M:%SZ"
    return (end - timedelta(days=30)).strftime(stamp), end.strftime(stamp)


def python_request(orders, mode, key, email, method_id, card_token, order_id, window):
    if mode == "search":
        return orders.search({"external_reference": key, "begin_date": window[0],
                              "end_date": window[1]})
    if mode == "3ds-result":
        return orders.get(order_id)

    headers = {"X-Idempotency-Key": key}
    payment_method = {"id": "pix", "type": "bank_transfer"}
    if mode == "pix":
        headers["X-Test-Token"] = "true"
    else:
        payment_method = {
            "id": method_id, "type": "debit_card" if mode == "debit" else "credit_card",
            "token": card_token,
        }
        if mode != "debit":
            payment_method["installments"] = 1
    body = {
        "type": "online", "processing_mode": "automatic",
        "external_reference": key, "total_amount": AMOUNT, "payer": {"email": email},
        "transactions": {"payments": [{"amount": AMOUNT, "payment_method": payment_method}]},
    }
    if mode == "3ds":
        body["config"] = {"online": {"transaction_security": {
            "validation": "on_fraud_risk", "liability_shift": "required",
        }}}
    return orders.create(body, mercadopago.config.RequestOptions(custom_headers=headers))


def safe_field(value):
    if isinstance(value, (str, int)) and re.fullmatch(r"[a-zA-Z0-9_.:-]{1,128}", str(value)):
        return str(value)
    return None


def report(label, operation, result):
    body = result["response"]
    details = []
    if isinstance(body, dict) and not 200 <= result["status"] < 300:
        errors = body.get("errors")
        entries = [body, *(errors if isinstance(errors, list) else [])]
        codes = [safe_field(entry.get("code") or entry.get("error"))
                 for entry in entries if isinstance(entry, dict)]
        details.extend(f"erro={code}" for code in dict.fromkeys(filter(None, codes)))
    request_id = safe_field(getattr(result, "request_id", None))
    if request_id:
        details.append(f"request_id={request_id}")
    print(f"{label} {operation} HTTP {result['status']}", *details)


def order_fields(body):
    fields = {"id": body["id"], "status": body["status"], "detail": body.get("status_detail"),
              "amount": body["total_amount"]}
    if not all(isinstance(value, str) and value for value in
               (fields["id"], fields["status"], fields["amount"])):
        raise ValueError("Order incompleta")
    payment, = body["transactions"]["payments"]
    if not isinstance(payment["status"], str) or not payment["status"]:
        raise ValueError("Transação sem status")
    method = payment["payment_method"]
    security = method.get("transaction_security") or {}
    fields.update(payment_status=payment["status"], payment_detail=payment.get("status_detail"),
                  payment_amount=payment["amount"], method_id=method["id"],
                  method_type=method["type"], qr=bool(method.get("qr_code")),
                  challenge=bool(security.get("url")), authentication=security.get("status"))
    return fields


def compare(mode, results):
    python, rust = results
    successes = [200 <= result["status"] < 300 for result in results]
    if python["status"] != rust["status"] or (
        (mode in ("search", "pix") or not all(successes)) and python != rust
    ):
        print("Divergência de status HTTP ou JSON de resposta.")
        return 1
    if not all(successes):
        print("Bloqueado: a API devolveu a mesma resposta de erro.")
        return 2
    if mode == "search":
        print("Consulta aprovada nos dois SDKs.")
        return 0

    fields = []
    for label, result in zip(("Python", "Rust"), results):
        try:
            order = order_fields(result["response"])
        except (KeyError, TypeError, ValueError, AttributeError):
            print(f"{label}: resposta sem os campos esperados da order e da transação.")
            return 2
        print(f"{label} order={safe_field(order.pop('id')) or 'ausente'}",
              f"status={safe_field(order['status'])}",
              f"transação={safe_field(order['payment_status'])}",
              f"3DS={safe_field(order['authentication'])}",
              f"QR={order['qr']} desafio={order['challenge']}")
        fields.append(order)
    if fields[0] != fields[1]:
        print("Divergência nos campos de negócio.")
        return 1
    order = fields[0]
    if mode == "pix" and not order["qr"]:
        print("Bloqueado: resposta Pix sem QR Code.")
        return 2
    if mode == "3ds" and (order["detail"] != "pending_challenge" or not order["challenge"]):
        print("Bloqueado: o desafio 3DS esperado não foi solicitado.")
        return 2
    if mode == "3ds-result" and order["detail"] == "pending_challenge":
        print("Bloqueado: desafio 3DS ainda pendente.")
        return 2
    print("Paridade dos campos de negócio confirmada.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    for mode in ("pix", *CARD_MODES, "3ds-result"):
        modes.add_argument(f"--{mode}", action="store_const", const=mode, dest="mode")
    mode = parser.parse_args().mode or "search"
    config = {**dotenv_values(ROOT / ".env"), **os.environ}

    def require(name):
        if not config.get(name):
            parser.error(f"Preencha {name} no .env para {mode}.")
        return config[name]

    token = require("MP_TEST_ACCESS_TOKEN")
    email = require("MP_TEST_PAYER_EMAIL") if mode in ("pix", *CARD_MODES) else ""
    key = (config.get("MP_IDEMPOTENCY_KEY") if mode == "pix" else None) or str(uuid4())
    rust_key = key
    python_card = rust_card = method_id = python_id = rust_id = ""
    if mode in CARD_MODES:
        python_card = config.get("MP_TEST_CARD_TOKEN_PYTHON")
        rust_card = config.get("MP_TEST_CARD_TOKEN_RUST")
        if python_card and rust_card:
            method_id = require("MP_TEST_CARD_METHOD_ID")
        else:
            sdk, public_key = mercadopago.SDK(token), config.get("MP_TEST_PUBLIC_KEY")
            method_id, python_card = test_card_token(sdk, mode, public_key)
            _, rust_card = test_card_token(sdk, mode, public_key)
            origin = "Public Key" if public_key else "Access Token"
            print(f"Tokens de teste gerados via {origin}: {method_id} {TEST_CARDS[mode][2]}")
        if python_card == rust_card:
            parser.error("Gere um token de cartão novo para cada SDK.")
        rust_key = str(uuid4())
    if mode == "3ds-result":
        python_id = require("MP_TEST_ORDER_ID_PYTHON")
        rust_id = require("MP_TEST_ORDER_ID_RUST")
        if not all(re.fullmatch(r"[A-Za-z0-9_-]+", value) for value in (python_id, rust_id)):
            parser.error("Informe IDs de order válidos para o resultado do 3DS.")

    subprocess.run(["cargo", "build", "--quiet", "--locked", "--example", "live_parity"],
                   cwd=ROOT, check=True)
    operation = "GET /v1/orders" if mode in ("search", "3ds-result") else "POST /v1/orders"
    if mode == "3ds-result":
        operation += "/{id}"
    window = search_window()
    print(f"Referência: {key}", flush=True)
    results = []
    try:
        python = python_request(mercadopago.SDK(token).order(), mode, key, email,
                                method_id, python_card, python_id, window)
        report("Python", operation, python)
        results.append(python)
    except MercadoPagoError as error:
        print(f"Python {operation} HTTP {error.status_code} ({type(error).__name__}).")
    except RequestException as error:
        cause = error
        while cause.__cause__ is not None:
            cause = cause.__cause__
        print(f"Python {operation} sem resposta HTTP ({type(cause).__name__}).")

    try:
        run = subprocess.run(
            ["cargo", "run", "--quiet", "--locked", "--example", "live_parity", "--", mode],
            cwd=ROOT, check=True, text=True, capture_output=True, timeout=90,
            env={**os.environ, "MP_TEST_ACCESS_TOKEN": token, "MP_PARITY_KEY": rust_key,
                 "MP_TEST_PAYER_EMAIL": email, "MP_PARITY_CARD_TOKEN": rust_card,
                 "MP_PARITY_CARD_METHOD_ID": method_id, "MP_PARITY_ORDER_ID": rust_id,
                 "MP_PARITY_BEGIN_DATE": window[0], "MP_PARITY_END_DATE": window[1]},
        )
        rust = json.loads(run.stdout)
        if "transport" in rust:
            print(f"Rust {operation} sem resposta HTTP ({rust['transport']}).")
        else:
            report("Rust", operation, rust)
            results.append(rust)
    except (subprocess.SubprocessError, json.JSONDecodeError) as error:
        print(f"Rust {operation} sem resultado ({type(error).__name__}).")

    return compare(mode, results) if len(results) == 2 else 2


if __name__ == "__main__":
    raise SystemExit(main())
