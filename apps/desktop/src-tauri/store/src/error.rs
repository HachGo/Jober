use std::fmt;

/// An error from the vault or the cache, shown to the frontend as a string.
#[derive(Debug)]
pub enum StoreError {
    Vault(keyring_core::Error),
    Cache(redb::Error),
    Io(std::io::Error),
}

impl fmt::Display for StoreError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            StoreError::Vault(e) => write!(f, "credential store: {e}"),
            StoreError::Cache(e) => write!(f, "offline cache: {e}"),
            StoreError::Io(e) => write!(f, "file: {e}"),
        }
    }
}

impl std::error::Error for StoreError {}

impl From<keyring_core::Error> for StoreError {
    fn from(e: keyring_core::Error) -> Self {
        StoreError::Vault(e)
    }
}

impl From<std::io::Error> for StoreError {
    fn from(e: std::io::Error) -> Self {
        StoreError::Io(e)
    }
}

// redb has one error type per step; all of them convert into redb::Error.
macro_rules! from_redb {
    ($($t:ty),*) => {$(
        impl From<$t> for StoreError {
            fn from(e: $t) -> Self {
                StoreError::Cache(e.into())
            }
        }
    )*};
}
from_redb!(
    redb::Error,
    redb::DatabaseError,
    redb::TransactionError,
    redb::TableError,
    redb::StorageError,
    redb::CommitError
);

pub type Result<T> = std::result::Result<T, StoreError>;
