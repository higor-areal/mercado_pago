use reqwest::Method;
use serde_json::{Value, json};

use crate::{Client, Error, Options, Response, SplitAmount};

impl Client {
    pub async fn update_escrows(
        &self,
        id: &str,
        body: &Value,
        options: Options<'_>,
    ) -> Result<Response, Error> {
        self.order(Method::PATCH, &[id, "escrows"], Some(body), options)
            .await
    }

    pub async fn invite_split_sellers(
        &self,
        body: &Value,
        options: Options<'_>,
    ) -> Result<Response, Error> {
        let request = self.request(Method::POST, &["v1", "split-consent"])?;
        self.send(request, Some(body), options).await
    }

    pub async fn split_consents(
        &self,
        filters: &[(&str, &str)],
        options: Options<'_>,
    ) -> Result<Response, Error> {
        let request = self
            .request(Method::GET, &["v1", "split-consent"])?
            .query(filters);
        self.send(request, None, options).await
    }
}

/// Adiciona participantes no formato da API (receiver_id, receiver_type, amount).
pub fn split(order: &mut Value, amount_type: SplitAmount, participants: Vec<Value>) {
    order["config"]["split_rules"]["amount_type"] = json!(match amount_type {
        SplitAmount::Fixed => "fixed",
        SplitAmount::Percentage => "percentage",
    });
    order["splits"] = json!(participants);
}
