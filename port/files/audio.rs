// SPDX-License-Identifier: GPL-3.0-or-later
//! Switch 2 port: the same `AudioOutput` over SDL's audio (source/audio.c), 48 kHz with blocks
//! of 960 frames, which plays without gaps on the console.
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::thread::{self, JoinHandle};
use std::time::Duration;

#[allow(unsafe_code)]
unsafe extern "C" {
    fn nx_audio_open(rate: i32, frames: i32) -> i32;
    fn nx_audio_queued() -> i32;
    fn nx_audio_queue(samples: *const f32, frames: i32);
    fn nx_audio_close();
}

const BLOCK_FRAMES: usize = 960;
const CHANNELS: usize = 2;
const POLL: Duration = Duration::from_millis(2);

/// Plays what a function renders, on a thread of its own. Stops when dropped.
pub struct AudioOutput {
    stop: Arc<AtomicBool>,
    underruns: Arc<AtomicU64>,
    thread: Option<JoinHandle<()>>,
}

impl AudioOutput {
    /// Opens the device at this rate, or returns `None`: the game then runs silent.
    #[allow(unsafe_code)]
    pub fn start(rate: u32, mut render: impl FnMut(&mut [f32]) + Send + 'static) -> Option<Self> {
        // SAFETY: called once; the device is closed after the thread is joined.
        if unsafe { nx_audio_open(rate as i32, BLOCK_FRAMES as i32) } == 0 {
            log::warn!("no audio device: running silent");
            return None;
        }
        let stop = Arc::new(AtomicBool::new(false));
        let underruns = Arc::new(AtomicU64::new(0));
        let (thread_stop, thread_underruns) = (stop.clone(), underruns.clone());
        let thread = thread::spawn(move || {
            let mut block = vec![0.0_f32; BLOCK_FRAMES * CHANNELS];
            let mut started = false;
            while !thread_stop.load(Ordering::Relaxed) {
                // SAFETY: the device is open while this thread runs.
                let queued = unsafe { nx_audio_queued() } as usize;
                if queued >= 3 * BLOCK_FRAMES {
                    thread::sleep(POLL);
                    started = true;
                    continue;
                }
                if started && queued == 0 {
                    thread_underruns.fetch_add(1, Ordering::Relaxed);
                }
                render(&mut block);
                // SAFETY: the block holds `BLOCK_FRAMES` stereo float frames.
                unsafe { nx_audio_queue(block.as_ptr(), BLOCK_FRAMES as i32) };
            }
        });
        Some(Self {
            stop,
            underruns,
            thread: Some(thread),
        })
    }

    /// How many times the queue ran dry: gaps in the sound, if not 0.
    #[must_use]
    pub fn underruns(&self) -> u64 {
        self.underruns.load(Ordering::Relaxed)
    }
}

impl Drop for AudioOutput {
    #[allow(unsafe_code)]
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
        if let Some(thread) = self.thread.take() {
            let _ = thread.join();
        }
        // SAFETY: nothing uses the device after the thread is gone.
        unsafe { nx_audio_close() };
    }
}
