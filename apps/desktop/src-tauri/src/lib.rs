use tauri::Manager;

mod store;

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        // develop.md §12: a second launch focuses the existing window.
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            if let Some(w) = app.get_webview_window("main") {
                let _ = w.unminimize();
                let _ = w.show();
                let _ = w.set_focus();
            }
        }))
        .setup(|app| store::init(app))
        .invoke_handler(tauri::generate_handler![
            store::vault_get,
            store::vault_set,
            store::vault_clear,
            store::cache_get,
            store::cache_set,
            store::cache_remove,
            store::cache_clear,
            store::cache_prune,
        ])
        .run(tauri::generate_context!())
        .expect("error while running job_get");
}
