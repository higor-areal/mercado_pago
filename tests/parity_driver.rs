use mercadopago_orders::{
    CardKind, Client, Error, Options, SplitAmount, card, enable_3ds, online_order, pix, split,
};
use serde_json::{Value, json};

const ID: &str = "ORDTEST1";
const TX: &str = "PAYTEST1";

#[tokio::main(flavor = "current_thread")]
async fn main() {
    let Ok(base) = std::env::var("MP_PARITY_BASE") else {
        return;
    };
    let client = Client::with_base_url("TEST-parity", &base).unwrap();
    let options = || Options {
        idempotency_key: Some("parity-001"),
        test_token: true,
    };

    let pix_order = online_order("cart-1", "10.00", "buyer@example.com", vec![pix("10.00")]);
    let mut credit = online_order(
        "cart-1",
        "10.00",
        "buyer@example.com",
        vec![card(
            "10.00",
            "master",
            "fake-card-token",
            CardKind::Credit { installments: 2 },
        )],
    );
    enable_3ds(&mut credit);
    let debit = online_order(
        "cart-1",
        "10.00",
        "buyer@example.com",
        vec![card("10.00", "elo", "fake-card-token", CardKind::Debit)],
    );
    let mut with_split = pix_order.clone();
    split(
        &mut with_split,
        SplitAmount::Percentage,
        vec![
            json!({"receiver_id": "123", "receiver_type": "owner", "amount": "60.00"}),
            json!({"receiver_id": "fake-consent", "receiver_type": "partner", "amount": "40.00"}),
        ],
    );
    assert!(matches!(
        client.create(&pix_order, Options::default()).await,
        Err(Error::MissingIdempotencyKey)
    ));
    let transaction = json!({"payments": [pix("10.00")]});
    let update = json!({"amount": "8.00"});
    let partial = json!({"transactions": [{"id": TX, "amount": "2.00"}]});
    let split_refund = json!({"splits": [{"receiver_id": "fake-consent", "amount": "1.00"}]});
    let oauth = json!({"grant_type": "refresh_token", "client_id": "123",
        "client_secret": "fake-secret", "refresh_token": "fake-refresh"});
    let responses = [
        client.create(&pix_order, options()).await,
        client.create(&credit, options()).await,
        client.create(&debit, options()).await,
        client.create(&with_split, options()).await,
        client.get(ID).await,
        client.search(&[("external_reference", "cart + 1")]).await,
        client.create_transaction(ID, &transaction, options()).await,
        client.update_transaction(ID, TX, &update, options()).await,
        client.delete_transaction(ID, TX, options()).await,
        client.process(ID, options()).await,
        client.capture(ID, options()).await,
        client.cancel(ID, options()).await,
        client.refund(ID, None, options()).await,
        client.refund(ID, Some(&partial), options()).await,
        client.refund(ID, Some(&split_refund), options()).await,
        client.get("missing").await,
        client.oauth_token(&oauth).await,
    ];
    let results: Vec<Value> = responses
        .into_iter()
        .map(|response| {
            let response = match response {
                Ok(response) | Err(Error::Api(response)) => response,
                Err(error) => panic!("{error}"),
            };
            json!({"status": response.status.as_u16(), "response": response.body})
        })
        .collect();
    println!("{}", json!(results));
}
