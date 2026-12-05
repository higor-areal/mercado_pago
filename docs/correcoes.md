# Correções

Divergências encontradas na validação de 2026-12-04, todas demonstradas por teste.

## 1. Corpo serializado diferente do Python (idempotência)

**Sintoma:** com a mesma chave de idempotência, o Python criou a order (201) e o Rust
recebeu `409 idempotency_key_already_used`.

**Causa:** a API compara os **bytes** do corpo para reconhecer uma repetição. Repetições
testadas com a mesma chave:

| Formato do corpo | Resposta |
| --- | --- |
| Igual ao Python (ordem de inserção, `", "` e `": "`) | 201, mesma order |
| Ordem de inserção, compacto | 409 |
| Chaves ordenadas, com espaços | 409 |
| Chaves ordenadas, compacto (Rust antigo) | 409 |

O Python usa `json.JSONEncoder().encode`; o Rust usava `serde_json` com chaves ordenadas
e sem espaços. Na prática, um retry do mesmo pedido pelo Rust falharia.

**Correção:**
- `src/json.rs`: serializa como o Python (separadores com espaço e `ensure_ascii`, isto é,
  tudo fora de ASCII imprimível vira `\uXXXX`, inclusive pares substitutos).
- `Cargo.toml`: `serde_json` com `preserve_order`, para manter a ordem de inserção.
- `src/client.rs`: envia esses bytes no corpo.
- Teste unitário em `src/json.rs` com a saída real do Python.

## 2. Ordem dos campos do cartão

**Sintoma:** com a comparação de bytes ativa, o crédito divergia na suíte local.

**Correção:** `card()` gera `id, type, token, installments`, a ordem da documentação.
Quem monta o `dict` no Python deve usar a mesma ordem para que a repetição seja aceita.

## 3. Suíte local cega para bytes

`tests/parity.py` comparava só o JSON interpretado e por isso não pegou a divergência 1.
Agora compara também os bytes do corpo (`raw_body`).

## 4. Busca sem datas

`GET /v1/orders` exige `begin_date` e `end_date` em RFC 3339 (`2026-12-01T00:00:00Z`).
Sem eles: `400 missing_required_params`; com data simples: `400 invalid_search_params`.
Não é defeito do SDK; os testes remotos passaram a enviar uma janela de 30 dias.

## 5. ID do débito Elo

A API exige `payment_method.id = "debelo"` para Elo débito; `"elo"` dá
`400 property_value`. A documentação do projeto e o teste remoto foram corrigidos.
A suíte local ainda usa `elo`, que é só um valor fictício.

## 6. Ferramentas de teste

- `tests/live_parity.py` gera tokens de cartão sozinho, como fazia a suíte de integração do
  SDK Python (`POST /v1/card_tokens` com o Access Token), ou com a Public Key.
- `tests/card_token_page.py` serve uma página local com o SDK JS. Dois defeitos corrigidos
  nela: repetia os tokens antigos a cada clique e fixava `master` como bandeira (agora usa o BIN).
