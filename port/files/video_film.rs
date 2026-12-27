// SPDX-License-Identifier: GPL-3.0-or-later
//! Switch 2 port: films converted on the PC (tools/convert_videos.py), `NAME.p2v` beside
//! `NAME.avi`: JPEG pictures and 48 kHz 16-bit stereo sound.
//!
//! "P2V1", u32 width, height, milliseconds, sound; then records:
//! 0, u32 time in ms, u32 length, JPEG  |  1, u32 length, samples
#![allow(unsafe_code)]
use std::fs::File;
use std::io::{self, BufReader, Read};
use std::path::Path;

use crate::{Picture, VideoError};

unsafe extern "C" {
    fn nx_jpeg(data: *const u8, size: i32, rgba: *mut u8, width: i32, height: i32) -> i32;
}

const LARGEST_RECORD: usize = 8 << 20;

/// What a film decodes to.
pub enum Decoded {
    /// A picture.
    Picture(Picture),
    /// Stereo sound.
    Sound(Vec<f32>),
}

/// A converted film.
pub struct Film {
    input: BufReader<File>,
    width: usize,
    height: usize,
    milliseconds: u32,
    sound: bool,
    /// The last two pictures, still compressed: the older one is held at the end.
    last: [Option<(u32, Vec<u8>)>; 2],
}

fn word(input: &mut impl Read) -> io::Result<u32> {
    let mut bytes = [0; 4];
    input.read_exact(&mut bytes)?;
    Ok(u32::from_le_bytes(bytes))
}

fn record(input: &mut impl Read) -> io::Result<Vec<u8>> {
    let length = word(input)? as usize;
    if length > LARGEST_RECORD {
        return Err(io::ErrorKind::InvalidData.into());
    }
    let mut bytes = vec![0; length];
    input.read_exact(&mut bytes)?;
    Ok(bytes)
}

#[allow(missing_docs, clippy::missing_errors_doc)]
impl Film {
    pub fn open(path: &Path, _track: usize, _rate: u32) -> Result<Self, VideoError> {
        let file = File::open(path.with_extension("p2v")).map_err(|_| VideoError::Unsupported)?;
        let mut input = BufReader::with_capacity(256 << 10, file);
        let header = |input: &mut BufReader<File>| -> io::Result<(u32, u32, u32, u32)> {
            let mut magic = [0; 4];
            input.read_exact(&mut magic)?;
            if &magic != b"P2V1" {
                return Err(io::ErrorKind::InvalidData.into());
            }
            Ok((word(input)?, word(input)?, word(input)?, word(input)?))
        };
        let (width, height, milliseconds, sound) =
            header(&mut input).map_err(|_| VideoError::Unsupported)?;
        if width == 0 || height == 0 || width > 4096 || height > 4096 {
            return Err(VideoError::Unsupported);
        }
        Ok(Self {
            input,
            width: width as usize,
            height: height as usize,
            milliseconds,
            sound: sound != 0,
            last: [None, None],
        })
    }
    pub fn width(&self) -> usize {
        self.width
    }
    pub fn height(&self) -> usize {
        self.height
    }
    pub fn milliseconds(&self) -> u32 {
        self.milliseconds
    }
    pub fn has_sound(&self) -> bool {
        self.sound
    }
    pub fn sound_name(&self) -> Option<&str> {
        None
    }

    fn picture(&self, milliseconds: u32, jpeg: &[u8]) -> Result<Picture, VideoError> {
        let mut rgba = vec![0; self.width * self.height * 4];
        // SAFETY: `rgba` holds width * height * 4 bytes.
        let ok = unsafe {
            nx_jpeg(
                jpeg.as_ptr(),
                jpeg.len() as i32,
                rgba.as_mut_ptr(),
                self.width as i32,
                self.height as i32,
            )
        };
        if ok == 0 {
            return Err(VideoError::Unsupported);
        }
        Ok(Picture { milliseconds, rgba })
    }

    pub fn decode(&mut self) -> Result<Option<Decoded>, VideoError> {
        let mut kind = [0; 1];
        if self.input.read_exact(&mut kind).is_err() {
            return Ok(None);
        }
        if kind[0] == 0 {
            let Ok((time, jpeg)) = word(&mut self.input)
                .and_then(|time| Ok((time, record(&mut self.input)?)))
            else {
                return Ok(None);
            };
            let picture = self.picture(time, &jpeg)?;
            self.last = [self.last[1].take(), Some((time, jpeg))];
            return Ok(Some(Decoded::Picture(picture)));
        }
        let Ok(bytes) = record(&mut self.input) else {
            return Ok(None);
        };
        let samples = bytes
            .chunks_exact(2)
            .map(|s| f32::from(i16::from_le_bytes([s[0], s[1]])) / 32768.0)
            .collect();
        Ok(Some(Decoded::Sound(samples)))
    }

    pub fn closing_picture(&mut self) -> Result<Option<Picture>, VideoError> {
        match self.last[0].as_ref().or(self.last[1].as_ref()) {
            Some((time, jpeg)) => self.picture(*time, jpeg).map(Some),
            None => Ok(None),
        }
    }
}
