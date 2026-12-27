// SPDX-License-Identifier: GPL-3.0-or-later
//! Switch 2 port: the MP3 music through dr_mp3 (source/media.c).
#![allow(unsafe_code)]
use std::ffi::{CString, c_char, c_void};
use std::path::Path;

use crate::VideoError;

unsafe extern "C" {
    fn nx_mp3_open(path: *const c_char, rate: i32) -> *mut c_void;
    fn nx_mp3_read(handle: *mut c_void, out: *mut f32, frames: i32) -> i32;
    fn nx_mp3_close(handle: *mut c_void);
}

const BLOCK_FRAMES: usize = 4096;

/// The music file.
pub struct Music(*mut c_void);

#[allow(missing_docs, clippy::missing_errors_doc)]
impl Music {
    pub fn open(path: &Path, rate: u32) -> Result<Self, VideoError> {
        let path = CString::new(path.to_string_lossy().as_bytes()).map_err(|_| VideoError::Unsupported)?;
        // SAFETY: the path is a C string.
        let handle = unsafe { nx_mp3_open(path.as_ptr(), rate as i32) };
        if handle.is_null() {
            return Err(VideoError::Unsupported);
        }
        Ok(Self(handle))
    }

    /// The next stereo frames; `None` at the end.
    pub fn decode(&mut self) -> Result<Option<Vec<f32>>, VideoError> {
        let mut block = vec![0.0_f32; BLOCK_FRAMES * 2];
        // SAFETY: the block holds `BLOCK_FRAMES` stereo frames.
        let frames = unsafe { nx_mp3_read(self.0, block.as_mut_ptr(), BLOCK_FRAMES as i32) };
        block.truncate(frames.max(0) as usize * 2);
        Ok((!block.is_empty()).then_some(block))
    }
}

impl Drop for Music {
    fn drop(&mut self) {
        // SAFETY: opened by nx_mp3_open, closed once.
        unsafe { nx_mp3_close(self.0) };
    }
}
