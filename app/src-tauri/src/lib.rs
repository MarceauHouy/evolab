// EvoLab desktop shell. All computation happens in the web view (Python engine in Pyodide);
// the shell only provides the window and native open/save dialogs.
#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_fs::init())
        .run(tauri::generate_context!())
        .expect("error while running EvoLab");
}
