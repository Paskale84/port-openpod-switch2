
/// Switch 2 port: the log goes to the SD card, synced line by line so a crash keeps it.
struct LogFile(std::fs::File);

impl std::io::Write for LogFile {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        self.0.write_all(bytes)?;
        let _ = self.0.sync_data();
        Ok(bytes.len())
    }
    fn flush(&mut self) -> std::io::Result<()> {
        self.0.flush()
    }
}

fn log_target() -> env_logger::Target {
    match std::fs::File::create("sdmc:/switch/openpod/log.txt") {
        Ok(file) => env_logger::Target::Pipe(Box::new(LogFile(file))),
        Err(_) => env_logger::Target::Stderr,
    }
}

#[allow(unsafe_code)]
unsafe extern "C" {
    fn nx_screen_size(width: *mut i32, height: *mut i32);
}

/// The window's size, asked once (source/pad.c).
pub(crate) fn screen_size() -> (u32, u32) {
    static SIZE: std::sync::OnceLock<(u32, u32)> = std::sync::OnceLock::new();
    *SIZE.get_or_init(|| {
        let (mut width, mut height) = (1920, 1080);
        // SAFETY: the function writes the two values.
        #[allow(unsafe_code)]
        unsafe {
            nx_screen_size(&mut width, &mut height);
        }
        log::info!("screen: {width}x{height}");
        (width as u32, height as u32)
    })
}

/// Called by source/main.c.
#[allow(unsafe_code)]
#[unsafe(no_mangle)]
pub extern "C" fn pod_main() -> i32 {
    std::panic::set_hook(Box::new(|info| log::error!("panic: {info}")));
    match main() {
        Ok(()) => 0,
        Err(error) => {
            log::error!("{error:?}");
            1
        }
    }
}
