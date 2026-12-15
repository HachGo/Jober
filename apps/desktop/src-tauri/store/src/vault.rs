use std::sync::Arc;

use keyring_core::{CredentialStore, Entry, Error};

use crate::error::Result;

/// One secret in the OS credential store, under `service` / `account`.
///
/// On Windows this is a generic credential in Credential Manager
/// ("Control Panel > Credential Manager > Windows Credentials"), readable only by
/// the signed-in Windows user.
pub struct Vault {
    entry: Entry,
}

impl Vault {
    /// The vault in this platform's credential store.
    pub fn open(service: &str, account: &str) -> Result<Vault> {
        Vault::in_store(&platform_store()?, service, account)
    }

    /// The vault in a given store (tests use the mock store).
    pub fn in_store(store: &Arc<CredentialStore>, service: &str, account: &str) -> Result<Vault> {
        Ok(Vault {
            entry: Entry::new_in_store(store, service, account)?,
        })
    }

    /// The stored secret, or None when there is none.
    pub fn get(&self) -> Result<Option<String>> {
        match self.entry.get_password() {
            Ok(s) => Ok(Some(s)),
            Err(Error::NoEntry) => Ok(None),
            Err(e) => Err(e.into()),
        }
    }

    pub fn set(&self, secret: &str) -> Result<()> {
        Ok(self.entry.set_password(secret)?)
    }

    /// Forget the secret. Forgetting one that is not there is fine.
    pub fn clear(&self) -> Result<()> {
        match self.entry.delete_credential() {
            Ok(()) | Err(Error::NoEntry) => Ok(()),
            Err(e) => Err(e.into()),
        }
    }
}

#[cfg(windows)]
fn platform_store() -> Result<Arc<CredentialStore>> {
    Ok(windows_native_keyring_store::Store::new()?)
}

#[cfg(target_os = "macos")]
fn platform_store() -> Result<Arc<CredentialStore>> {
    Ok(apple_native_keyring_store::keychain::Store::new()?)
}

#[cfg(target_os = "linux")]
fn platform_store() -> Result<Arc<CredentialStore>> {
    Ok(linux_keyutils_keyring_store::Store::new()?)
}

#[cfg(not(any(windows, target_os = "macos", target_os = "linux")))]
fn platform_store() -> Result<Arc<CredentialStore>> {
    Err(Error::NoDefaultStore.into())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn vault() -> Vault {
        let store: Arc<CredentialStore> = keyring_core::mock::Store::new().unwrap();
        Vault::in_store(&store, "com.jobget.test", "refresh_token").unwrap()
    }

    #[test]
    fn empty_vault_has_no_secret() {
        assert_eq!(vault().get().unwrap(), None);
    }

    #[test]
    fn secret_round_trips_and_is_replaced() {
        let v = vault();
        v.set("first").unwrap();
        v.set("second").unwrap();
        assert_eq!(v.get().unwrap().as_deref(), Some("second"));
    }

    #[test]
    fn clearing_forgets_the_secret_and_can_repeat() {
        let v = vault();
        v.set("token").unwrap();
        v.clear().unwrap();
        v.clear().unwrap();
        assert_eq!(v.get().unwrap(), None);
    }
}
