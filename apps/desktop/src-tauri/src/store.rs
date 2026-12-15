//! Tauri commands over the local storage in the `jobget-store` crate.
//! The frontend calls them through `src/lib/native.ts`; keep the names in step.

use std::time::Duration;

use jobget_store::{Cache, StoreError, Vault};
use tauri::{App, Manager, State};

/// The offline cache file, in the app's local data folder
/// (Windows: %LOCALAPPDATA%\<identifier>\, next to the webview's own data).
const CACHE_FILE: &str = "cache.redb";
/// Account name of the refresh token in the credential store; the service name is the
/// app identifier from tauri.conf.json, so a renamed app does not read another's token.
const VAULT_ACCOUNT: &str = "refresh_token";

/// The vault, or why the platform has none (the app still runs, logged out each start).
pub struct VaultState(Result<Vault, String>);

/// Open the vault and the cache and hand them to Tauri. Never fails the app: a cache
/// that cannot be opened falls back to memory, a missing vault fails only its commands.
pub fn init(app: &App) -> Result<(), Box<dyn std::error::Error>> {
    let vault = Vault::open(&app.config().identifier, VAULT_ACCOUNT).map_err(|e| e.to_string());
    if let Err(e) = &vault {
        eprintln!("credential store unavailable: {e}");
    }
    app.manage(VaultState(vault));

    let dir = app.path().app_local_data_dir()?;
    let cache = std::fs::create_dir_all(&dir)
        .map_err(StoreError::from)
        .and_then(|()| Cache::open(&dir.join(CACHE_FILE)))
        .or_else(|e| {
            eprintln!("offline cache kept in memory: {e}");
            Cache::in_memory()
        })?;
    app.manage(cache);
    Ok(())
}

fn text(e: StoreError) -> String {
    e.to_string()
}

fn vault<'a>(state: &'a State<'_, VaultState>) -> Result<&'a Vault, String> {
    state.0.as_ref().map_err(Clone::clone)
}

#[tauri::command]
pub fn vault_get(state: State<'_, VaultState>) -> Result<Option<String>, String> {
    vault(&state)?.get().map_err(text)
}

#[tauri::command]
pub fn vault_set(state: State<'_, VaultState>, secret: String) -> Result<(), String> {
    vault(&state)?.set(&secret).map_err(text)
}

#[tauri::command]
pub fn vault_clear(state: State<'_, VaultState>) -> Result<(), String> {
    vault(&state)?.clear().map_err(text)
}

#[tauri::command]
pub fn cache_get(cache: State<'_, Cache>, key: String) -> Result<Option<String>, String> {
    cache.get(&key).map_err(text)
}

#[tauri::command]
pub fn cache_set(cache: State<'_, Cache>, key: String, value: String) -> Result<(), String> {
    cache.set(&key, &value).map_err(text)
}

#[tauri::command]
pub fn cache_remove(cache: State<'_, Cache>, key: String) -> Result<(), String> {
    cache.remove(&key).map_err(text)
}

#[tauri::command]
pub fn cache_clear(cache: State<'_, Cache>) -> Result<(), String> {
    cache.clear().map_err(text)
}

/// The frontend owns the max age (src/lib/config.ts) and passes it in.
#[tauri::command]
pub fn cache_prune(cache: State<'_, Cache>, max_age_ms: u64) -> Result<(), String> {
    cache.prune(Duration::from_millis(max_age_ms)).map_err(text)
}
