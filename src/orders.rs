use reqwest::Method;
use serde_json::Value;

use crate::{Client, Error, Options, Response};

impl Client {
    pub async fn create(&self, body: &Value, options: Options<'_>) -> Result<Response, Error> {
        self.order(Method::POST, &[], Some(body), options).await
    }

    pub async fn get(&self, id: &str) -> Result<Response, Error> {
        self.order(Method::GET, &[id], None, Options::default())
            .await
    }

    pub async fn search(&self, filters: &[(&str, &str)]) -> Result<Response, Error> {
        let request = self.request(Method::GET, &["v1", "orders"])?.query(filters);
        self.send(request, None, Options::default()).await
    }

    pub async fn process(&self, id: &str, options: Options<'_>) -> Result<Response, Error> {
        self.order(Method::POST, &[id, "process"], None, options)
            .await
    }

    pub async fn capture(&self, id: &str, options: Options<'_>) -> Result<Response, Error> {
        self.order(Method::POST, &[id, "capture"], None, options)
            .await
    }

    pub async fn cancel(&self, id: &str, options: Options<'_>) -> Result<Response, Error> {
        self.order(Method::POST, &[id, "cancel"], None, options)
            .await
    }

    /// Use None para reembolso total e JSON para reembolso parcial.
    pub async fn refund(
        &self,
        id: &str,
        body: Option<&Value>,
        options: Options<'_>,
    ) -> Result<Response, Error> {
        self.order(Method::POST, &[id, "refund"], body, options)
            .await
    }

    pub async fn create_transaction(
        &self,
        id: &str,
        body: &Value,
        options: Options<'_>,
    ) -> Result<Response, Error> {
        self.order(Method::POST, &[id, "transactions"], Some(body), options)
            .await
    }

    pub async fn update_transaction(
        &self,
        id: &str,
        transaction_id: &str,
        body: &Value,
        options: Options<'_>,
    ) -> Result<Response, Error> {
        self.order(
            Method::PUT,
            &[id, "transactions", transaction_id],
            Some(body),
            options,
        )
        .await
    }

    pub async fn delete_transaction(
        &self,
        id: &str,
        transaction_id: &str,
        options: Options<'_>,
    ) -> Result<Response, Error> {
        self.order(
            Method::DELETE,
            &[id, "transactions", transaction_id],
            None,
            options,
        )
        .await
    }

    pub(crate) async fn order(
        &self,
        method: Method,
        tail: &[&str],
        body: Option<&Value>,
        options: Options<'_>,
    ) -> Result<Response, Error> {
        if method == Method::POST
            && options
                .idempotency_key
                .is_none_or(|key| key.trim().is_empty())
        {
            return Err(Error::MissingIdempotencyKey);
        }
        let mut segments = vec!["v1", "orders"];
        segments.extend_from_slice(tail);
        self.send(self.request(method, &segments)?, body, options)
            .await
    }
}
