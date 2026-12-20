#![windows_subsystem = "windows"]

mod service;

use service::Session;
use std::{
    ptr,
    sync::{
        atomic::{AtomicBool, Ordering::SeqCst},
        mpsc, Arc,
    },
    thread,
    time::Duration,
};
use tauri::{
    webview::NewWindowResponse, Manager, Url, WebviewUrl, WebviewWindow, WebviewWindowBuilder,
    WindowEvent,
};
use windows_sys::Win32::UI::WindowsAndMessaging::{
    MessageBoxW, IDYES, MB_DEFBUTTON2, MB_ICONERROR, MB_ICONWARNING, MB_YESNO,
};

const TITLE: &str = "Audiobook Studio";

fn dialog(window: Option<&WebviewWindow>, text: &str, style: u32) -> i32 {
    let hwnd = window
        .and_then(|w| w.hwnd().ok())
        .map_or(ptr::null_mut(), |h| h.0);
    let message = text.encode_utf16().chain([0]).collect::<Vec<_>>();
    let title = TITLE.encode_utf16().chain([0]).collect::<Vec<_>>();
    // SAFETY: both strings are NUL terminated and live until the modal returns.
    unsafe { MessageBoxW(hwnd, message.as_ptr(), title.as_ptr(), style) }
}

fn allowed(url: &Url, port: u16) -> bool {
    if port == 0 {
        return url.scheme() == "http"
            && url.host_str() == Some("tauri.localhost")
            && url.port().is_none();
    }
    url.scheme() == "http" && url.host_str() == Some("127.0.0.1") && url.port() == Some(port)
}

// Closing the native window bypasses browser navigation. Consult the editor's
// existing beforeunload handlers while the service can still save changes.
fn may_close(frame: &WebviewWindow, checks: &mpsc::Sender<mpsc::Sender<bool>>) -> bool {
    let (send, receive) = mpsc::channel();
    let _ = frame.eval_with_callback(
        "window.dispatchEvent(new Event('beforeunload', { cancelable: true }))",
        move |value| {
            let _ = send.send(value);
        },
    );
    let response = receive.recv_timeout(Duration::from_secs(2));
    let (reply, result) = mpsc::channel();
    let _ = checks.send(reply);
    let busy = result.recv_timeout(Duration::from_secs(2)).unwrap_or(true);
    let prompt = match (response.as_deref(), busy) {
        (Ok("true"), false) => return true,
        (Ok("true"), true) => "Work is still active. Closing Studio may interrupt a job.",
        (Ok("false"), false) => "Closing Studio will discard unsaved changes.",
        (Ok("false"), true) => {
            "Closing Studio will discard unsaved changes and may interrupt a job."
        }
        _ => {
            "Studio could not check for unsaved changes. Closing may lose edits or interrupt work."
        }
    };
    dialog(
        Some(frame),
        &format!("{prompt}\n\nClose anyway?"),
        MB_YESNO | MB_DEFBUTTON2 | MB_ICONWARNING,
    ) == IDYES
}

fn setup(app: &mut tauri::App) -> Result<(), Box<dyn std::error::Error>> {
    let session = Arc::new(Session::default());
    let gate = Arc::clone(&session);
    let window = WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
        .title(TITLE)
        .inner_size(1320.0, 840.0)
        .min_inner_size(800.0, 480.0)
        .prevent_overflow()
        .center()
        // Leave HTML file inputs and native downloads to WebView2.
        .disable_drag_drop_handler()
        .on_navigation(move |url| allowed(url, gate.port.load(SeqCst)))
        .on_new_window(|_, _| NewWindowResponse::Deny)
        .build()?;

    let state = Arc::clone(&session);
    let frame = window.clone();
    let checking = Arc::new(AtomicBool::new(false));
    let (checks, requests) = mpsc::channel();
    window.on_window_event(move |event| {
        if let WindowEvent::CloseRequested { api, .. } = event {
            api.prevent_close();
            if state.closing.load(SeqCst) || checking.swap(true, SeqCst) {
                return;
            }
            let frame = frame.clone();
            let state = Arc::clone(&state);
            let checking = Arc::clone(&checking);
            let checks = checks.clone();
            // Keep the UI thread available for the script callback.
            thread::spawn(move || {
                if may_close(&frame, &checks) {
                    state.closing.store(true, SeqCst);
                    let _ = frame.set_title("Closing Audiobook Studio…");
                    let _ = frame.set_enabled(false);
                }
                checking.store(false, SeqCst);
            });
        }
    });

    let log = app.path().app_local_data_dir()?.join("desktop.log");
    thread::spawn(move || {
        if let Err(err) = service::supervise(&window, &session, &log, requests) {
            if !session.closing.load(SeqCst) {
                dialog(
                    Some(&window),
                    &format!("{err}\n\nCheck the service log at\n{}", log.display()),
                    MB_ICONERROR,
                );
                window.app_handle().exit(1);
                return;
            }
        }
        window.app_handle().exit(0);
    });
    Ok(())
}

fn main() {
    if let Err(err) = tauri::Builder::default()
        .setup(|app| {
            if let Err(err) = setup(app) {
                dialog(None, &err.to_string(), MB_ICONERROR);
                app.handle().exit(1);
            }
            Ok(())
        })
        .run(tauri::generate_context!())
    {
        dialog(None, &err.to_string(), MB_ICONERROR);
        std::process::exit(1);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn navigation_pins_the_private_origin_after_launch() {
        let splash = Url::parse("http://tauri.localhost/").unwrap();
        let editor = Url::parse("http://127.0.0.1:62123/studio/").unwrap();
        assert!(allowed(&splash, 0));
        assert!(!allowed(&editor, 0));
        assert!(!allowed(&splash, 62123));
        assert!(allowed(&editor, 62123));
        assert!(!allowed(&editor, 62124));
        assert!(!allowed(
            &Url::parse("http://127.0.0.1.example.com:62123/").unwrap(),
            62123
        ));
    }
}
