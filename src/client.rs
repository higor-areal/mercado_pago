use reqwest::{Method, Url, header};
use serde_json::Value;
use std::time::Duration;

use crate::{Error, Options, Response};

pub struct Client {
    http: reqwest::Client,
    base: Url,
    bearer: header::HeaderValue,
}

impl Client {
    pub fn new(access_token: &str) -> Result<Self, Error> {
        Self::with_base_url(access_token, "https://api.mercadopago.com")
    }

    /// Permite usar um servidor de teste local.
    pub fn with_base_url(access_token: &str, base_url: &str) -> Result<Self, Error> {
        if access_token.is_empty() || access_token.chars().any(char::is_whitespace) {
            return Err(Error::InvalidToken);
        }
        let mut bearer = header::HeaderValue::from_str(&format!("Bearer {access_token}"))
            .map_err(|_| Error::InvalidToken)?;
        bearer.set_sensitive(true);
        let base = Url::parse(base_url).map_err(|_| Error::InvalidPath)?;
        if !matches!(base.scheme(), "https" | "http")
            || base.host_str().is_none()
            || !base.username().is_empty()
            || base.password().is_some()
            || base.query().is_some()
            || base.fragment().is_some()
            || (base.scheme() == "http"
                && !matches!(base.host_str(), Some("localhost" | "127.0.0.1" | "[::1]")))
        {
            return Err(Error::InvalidPath);
        }
        let http = reqwest::Client::builder()
            .timeout(Duration::from_secs(30))
            .redirect(reqwest::redirect::Policy::none())
            .build()?;
        Ok(Self { http, base, bearer })
    }

    pub(crate) fn request(
        &self,
        method: Method,
        segments: &[&str],
    ) -> Result<reqwest::RequestBuilder, Error> {
        if segments
            .iter()
            .any(|segment| matches!(*segment, "" | "." | ".."))
        {
            return Err(Error::InvalidPath);
        }
        let mut url = self.base.clone();
        url.path_segments_mut()
            .map_err(|_| Error::InvalidPath)?
            .pop_if_empty()
            .extend(segments);
        let writes_json = matches!(method, Method::POST | Method::PUT);
        let mut request = self
            .http
            .request(method, url)
            .header(header::ACCEPT, "application/json");
        if writes_json {
            request = request.header(header::CONTENT_TYPE, "application/json");
        }
        Ok(request)
    }

    pub(crate) async fn send(
        &self,
        mut request: reqwest::RequestBuilder,
        body: Option<&Value>,
        options: Options<'_>,
    ) -> Result<Response, Error> {
        request = request.header(header::AUTHORIZATION, self.bearer.clone());
        if let Some(key) = options.idempotency_key {
            request = request.header("X-Idempotency-Key", key);
        }
        if options.test_token {
            request = request.header("X-Test-Token", "true");
        }
        if let Some(body) = body {
            request = request.body(crate::json::to_python_bytes(body));
        }
        self.send_response(request).await
    }

    async fn send_response(&self, request: reqwest::RequestBuilder) -> Result<Response, Error> {
        let response = request.send().await?;
        let status = response.status();
        let bytes = response.bytes().await?;
        let body = if bytes.is_empty() {
            Value::Null
        } else {
            serde_json::from_slice(&bytes)
                .unwrap_or_else(|_| Value::String(String::from_utf8_lossy(&bytes).into_owned()))
        };
        let response = Response { status, body };
        if status.is_success() {
            Ok(response)
        } else {
            Err(Error::Api(response))
        }
    }
}
