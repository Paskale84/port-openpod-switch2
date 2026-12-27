// SPDX-License-Identifier: GPL-3.0-or-later
//! Switch 2 port: there is no folder dialog; the data is in `sdmc:/switch/openpod/DATA`.
use std::path::PathBuf;

pub(crate) fn pick_data_dir() -> Option<PathBuf> {
    None
}
