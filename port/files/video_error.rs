// SPDX-License-Identifier: GPL-3.0-or-later
use thiserror::Error;

/// Switch 2 port: films and music are not decoded yet.
#[derive(Debug, Error)]
pub enum VideoError {
    /// No decoder in this build.
    #[error("films and music are not supported on this build yet")]
    Unsupported,
}
