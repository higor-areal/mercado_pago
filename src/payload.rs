use serde_json::{Value, json};

use crate::CardKind;

pub fn online_order(reference: &str, total: &str, email: &str, payments: Vec<Value>) -> Value {
    json!({
        "type": "online",
        "processing_mode": "automatic",
        "external_reference": reference,
        "total_amount": total,
        "payer": { "email": email },
        "transactions": { "payments": payments }
    })
}

pub fn pix(amount: &str) -> Value {
    json!({
        "amount": amount,
        "payment_method": { "id": "pix", "type": "bank_transfer" }
    })
}

pub fn card(amount: &str, id: &str, token: &str, kind: CardKind) -> Value {
    // A ordem segue a documentação: a API compara os bytes na idempotência.
    let kind_name = match kind {
        CardKind::Credit { .. } => "credit_card",
        CardKind::Debit => "debit_card",
    };
    let mut method = json!({ "id": id, "type": kind_name, "token": token });
    if let CardKind::Credit { installments } = kind {
        method["installments"] = json!(installments);
    }
    json!({ "amount": amount, "payment_method": method })
}

/// Configura a autenticação por risco em uma order criada com online_order.
pub fn enable_3ds(order: &mut Value) {
    order["config"]["online"]["transaction_security"] = json!({
        "validation": "on_fraud_risk",
        "liability_shift": "required"
    });
}
