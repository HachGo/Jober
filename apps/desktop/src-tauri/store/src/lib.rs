//! Local storage for the job_get desktop app.
//!
//! - [`Vault`]: one secret (the refresh token) in the OS credential store
//!   (Windows Credential Manager), never in a plain file.
//! - [`Cache`]: an offline cache of API responses in one local file, so the app
//!   shows the last data at once and keeps working without a network.
//!
//! Everything here is a cache or a session: the account's data lives on the server.

mod cache;
mod error;
mod vault;

pub use cache::Cache;
pub use error::StoreError;
pub use vault::Vault;
