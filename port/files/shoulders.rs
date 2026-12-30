// SPDX-License-Identifier: GPL-3.0-or-later
//! Switch 2 port: L and R in the menus.
//!
//! * The track menu: the page of 16 tracks before, or the next.
//! * The car menu: the car before, or the next.

use open_pod_formats::menu::OptionState;
use open_pod_frame::TextDraw;
use open_pod_hud::TextSize;

use crate::front_end::FrontEnd;
use crate::function::Function;
use crate::handlers::{cars, tracks};
use crate::menu_id::MenuId;
use crate::results::FONT;

impl FrontEnd {
    /// L (`on` false) or R.
    pub(crate) fn shoulder(&mut self, on: bool) {
        match self.menu_id() {
            MenuId::Tracks => {
                let focus = self.focus;
                self.run(if on {
                    Function::NextTracks
                } else {
                    Function::PreviousTracks
                });
                // The page turns under the cursor, unless its place is gone.
                if self.option(focus).state == OptionState::Selectable {
                    self.focus = focus;
                }
            }
            // A random car cannot be changed.
            MenuId::Cars if self.option(cars::NEXT).state == OptionState::Selectable => {
                self.switch_car(if on { 1 } else { -1 });
            }
            _ => {}
        }
    }

    /// The line that says what L and R do, where no option is in its way.
    pub(crate) fn shoulder_hint(&self, menu: MenuId) -> Option<TextDraw> {
        let italian = self.settings.language == open_pod_data::Language::Italian;
        let text = match menu {
            MenuId::Tracks => {
                let pages = self.catalog.tracks.len().div_ceil(tracks::PER_PAGE);
                if pages < 2 {
                    return None;
                }
                let page = self.page / tracks::PER_PAGE + 1;
                let word = if italian { "Piste" } else { "Tracks" };
                format!("L / R: {word} {page}/{pages}")
            }
            MenuId::Cars => {
                let word = if italian { "Auto" } else { "Cars" };
                format!("L / R: {word} {}/{}", self.car + 1, self.catalog.cars.len())
            }
            _ => return None,
        };
        let (width, height) = self
            .fonts
            .get(FONT)
            .measure(text.as_bytes(), TextSize::Half);
        let x = 320 - width / 2;
        let free = |y: &i32| {
            !self.menus[self.current].options.iter().any(|option| {
                let frame = &option.frame;
                option.state != OptionState::Hidden
                    && frame.left < x + width
                    && frame.right > x
                    && frame.top < *y
                    && frame.bottom > *y - height
            })
        };
        // From the foot of the 640 x 480 screen up, then its head.
        let y = (440..=474).rev().step_by(4).chain([20, 24, 28]).find(free);
        Some(TextDraw {
            font: FONT,
            size: TextSize::Half,
            x,
            y: y.unwrap_or(474),
            text,
        })
    }
}
