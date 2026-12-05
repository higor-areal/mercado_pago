"""Página local para gerar tokens de cartão de teste com o SDK JavaScript v2.

Uso: .venv/bin/python tests/card_token_page.py e abra http://127.0.0.1:8765
Os tokens aparecem só no navegador; o servidor não registra requisições.
"""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
PORT = 8765

PAGE = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Tokens de cartão de teste</title>
<script src="https://sdk.mercadopago.com/js/v2"></script>
<script src="https://www.mercadopago.com/v2/security.js" view="checkout"></script>
<style>
 body{font:15px system-ui;max-width:640px;margin:2rem auto;padding:0 1rem}
 .f{height:2.4rem;border:1px solid #999;border-radius:4px;padding:0 .5rem;margin:.2rem 0 .8rem}
 input{font:inherit;width:100%;box-sizing:border-box}
 pre{background:#eee;padding:.8rem;white-space:pre-wrap;word-break:break-all}
</style></head><body>
<h1>Tokens de cartão de teste</h1>
<p>Cartão oficial de teste: Mastercard <b>5480 8328 0103 3311</b>, validade <b>11/30</b>,
CVV <b>123</b>. O titular define o cenário (<code>APRO-CHOK</code> = desafio 3DS aprovado).</p>
<label>Número</label><div id="cardNumber" class="f"></div>
<label>Validade (MM/AA)</label><div id="expirationDate" class="f"></div>
<label>CVV</label><div id="securityCode" class="f"></div>
<label>Titular</label><input id="holder" class="f" value="APRO-CHOK">
<label>CPF</label><input id="cpf" class="f" value="12345678909">
<button id="go">Gerar token para Python e Rust</button>
<p id="msg"></p><pre id="out" hidden></pre>
<script>
const mp = new MercadoPago(__KEY__, {locale: "pt-BR"});
const opts = {placeholder: ""};
mp.fields.create("cardNumber", opts).mount("cardNumber");
mp.fields.create("expirationDate", opts).mount("expirationDate");
mp.fields.create("securityCode", opts).mount("securityCode");
document.getElementById("go").onclick = async () => {
  const msg = document.getElementById("msg");
  const tokens = [];  // Tokens novos a cada clique; cada um vale uma vez.
  try {
    // Cada chamada gera um token novo de uso único; são necessários dois.
    while (tokens.length < 2) {
      const t = await mp.fields.createCardToken({
        cardholderName: document.getElementById("holder").value,
        identificationType: "CPF",
        identificationNumber: document.getElementById("cpf").value,
      });
      tokens.push(t);
    }
    // A bandeira vem do BIN, para não divergir do cartão digitado.
    const methods = await mp.getPaymentMethods({bin: tokens[0].first_six_digits});
    const methodId = methods.results.length ? methods.results[0].id : "desconhecido";
    const out = document.getElementById("out");
    out.hidden = false;
    out.textContent = "MP_TEST_CARD_TOKEN_PYTHON=" + tokens[0].id +
      "\\nMP_TEST_CARD_TOKEN_RUST=" + tokens[1].id +
      "\\nMP_TEST_CARD_METHOD_ID=" + methodId +
      "\\n# ID de sessão do dispositivo (security.js): " + (window.MP_DEVICE_SESSION_ID || "ausente");
    msg.textContent = "Tokens novos gerados em " + new Date().toLocaleTimeString() + ". Cole as linhas no .env; eles expiram em poucos minutos.";
  } catch (e) {
    msg.textContent = "Falha: " + JSON.stringify(e);
  }
};
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        data = self.server.page.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_args):
        pass


def main():
    key = dotenv_values(ROOT / ".env").get("MP_TEST_PUBLIC_KEY")
    if not key:
        raise SystemExit("Preencha MP_TEST_PUBLIC_KEY no .env.")
    server = HTTPServer(("127.0.0.1", PORT), Handler)
    server.page = PAGE.replace("__KEY__", json.dumps(key).replace("<", "\\u003c"))
    print(f"Abra http://127.0.0.1:{PORT} no navegador. Ctrl+C encerra.", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
