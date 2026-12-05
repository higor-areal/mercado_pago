use reqwest::Method;
use serde_json::Value;

use crate::{Client, Error, Options, Response};

impl Client {
    /// Troca ou renova um token com o JSON documentado de /oauth/token.
    /// O corpo contém credenciais e deve ser tratado como segredo.
    pub async fn oauth_token(&self, grant: &Value) -> Result<Response, Error> {
        let request = self.request(Method::POST, &["oauth", "token"])?;
        self.send(request, Some(grant), Options::default()).await
    }
}
