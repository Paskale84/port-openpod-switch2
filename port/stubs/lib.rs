//! The part of gilrs that open-pod uses, on top of libnx's pad: one controller (player 1 or
//! handheld). Buttons are mapped by their printed names, so the Switch's A confirms.
use std::collections::VecDeque;

unsafe extern "C" {
    /// Returns libnx's button bits and writes the two sticks (-32767..32767, up positive).
    fn nx_pad(sticks: *mut i32) -> u64;
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Button {
    South,
    East,
    North,
    West,
    LeftTrigger,
    LeftTrigger2,
    RightTrigger,
    RightTrigger2,
    Select,
    Start,
    LeftThumb,
    RightThumb,
    DPadUp,
    DPadDown,
    DPadLeft,
    DPadRight,
}

/// In the order of libnx's bits: A B X Y StickL StickR L R ZL ZR Plus Minus Left Up Right Down.
const BUTTONS: [Button; 16] = [
    Button::South,
    Button::East,
    Button::West,
    Button::North,
    Button::LeftThumb,
    Button::RightThumb,
    Button::LeftTrigger,
    Button::RightTrigger,
    Button::LeftTrigger2,
    Button::RightTrigger2,
    Button::Start,
    Button::Select,
    Button::DPadLeft,
    Button::DPadUp,
    Button::DPadRight,
    Button::DPadDown,
];

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Axis {
    LeftStickX,
    LeftStickY,
    LeftZ,
    RightStickX,
    RightStickY,
    RightZ,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct GamepadId(usize);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Code(u8);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum MappingSource {
    SdlMappings,
    None,
}

#[derive(Clone, Copy, Debug)]
pub enum EventType {
    ButtonPressed(Button, Code),
    ButtonReleased(Button, Code),
    Connected,
    Disconnected,
}

#[derive(Clone, Copy, Debug)]
pub struct Event {
    pub id: GamepadId,
    pub event: EventType,
}

pub mod ev {
    pub mod state {
        #[derive(Clone, Copy, Debug, Default)]
        pub struct ButtonData(pub(crate) f32);
        impl ButtonData {
            pub fn value(&self) -> f32 {
                self.0
            }
        }

        #[derive(Clone, Copy, Debug, Default)]
        pub struct AxisData(pub(crate) f32);
        impl AxisData {
            pub fn value(&self) -> f32 {
                self.0
            }
        }
    }
}

use ev::state::{AxisData, ButtonData};

#[derive(Debug, Default)]
struct State {
    bits: u64,
    buttons: [ButtonData; 16],
    sticks: [AxisData; 4],
}

#[derive(Debug)]
pub struct Error;

impl std::fmt::Display for Error {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str("no controller support")
    }
}

#[derive(Debug, Default)]
pub struct Gilrs {
    state: State,
    events: VecDeque<Event>,
    read: bool,
}

impl Gilrs {
    pub fn new() -> Result<Self, Error> {
        Ok(Self::default())
    }

    /// Reads the pad once per round of calls; `None` ends the round.
    pub fn next_event(&mut self) -> Option<Event> {
        if !self.read {
            self.read = true;
            self.update();
        }
        let event = self.events.pop_front();
        if event.is_none() {
            self.read = false;
        }
        event
    }

    fn update(&mut self) {
        let mut sticks = [0_i32; 4];
        // SAFETY: nx_pad writes four values.
        let bits = unsafe { nx_pad(sticks.as_mut_ptr()) };
        for (index, &button) in BUTTONS.iter().enumerate() {
            let mask = 1_u64 << index;
            let (now, before) = (bits & mask != 0, self.state.bits & mask != 0);
            self.state.buttons[index] = ButtonData(if now { 1.0 } else { 0.0 });
            if now != before {
                let code = Code(index as u8);
                let event = if now {
                    EventType::ButtonPressed(button, code)
                } else {
                    EventType::ButtonReleased(button, code)
                };
                self.events.push_back(Event {
                    id: GamepadId(0),
                    event,
                });
            }
        }
        self.state.bits = bits;
        for (data, value) in self.state.sticks.iter_mut().zip(sticks) {
            *data = AxisData((value as f32 / 32767.0).clamp(-1.0, 1.0));
        }
    }

    pub fn gamepad(&self, id: GamepadId) -> Gamepad<'_> {
        Gamepad {
            id,
            state: &self.state,
        }
    }

    pub fn gamepads(&self) -> impl Iterator<Item = (GamepadId, Gamepad<'_>)> {
        std::iter::once((GamepadId(0), self.gamepad(GamepadId(0))))
    }
}

#[derive(Clone, Copy, Debug)]
pub struct Gamepad<'a> {
    id: GamepadId,
    state: &'a State,
}

fn index_of(button: Button) -> usize {
    BUTTONS.iter().position(|&b| b == button).unwrap_or(0)
}

impl<'a> Gamepad<'a> {
    pub fn id(&self) -> GamepadId {
        self.id
    }

    pub fn name(&self) -> &'static str {
        "Switch controller"
    }

    pub fn uuid(&self) -> [u8; 16] {
        *b"switch2-pad-0001"
    }

    pub fn mapping_source(&self) -> MappingSource {
        MappingSource::SdlMappings
    }

    pub fn is_pressed(&self, button: Button) -> bool {
        self.state.bits & (1 << index_of(button)) != 0
    }

    pub fn button_code(&self, button: Button) -> Option<Code> {
        Some(Code(index_of(button) as u8))
    }

    pub fn button_data(&self, button: Button) -> Option<&'a ButtonData> {
        self.state.buttons.get(index_of(button))
    }

    pub fn axis_data(&self, axis: Axis) -> Option<&'a AxisData> {
        let index = match axis {
            Axis::LeftStickX => 0,
            Axis::LeftStickY => 1,
            Axis::RightStickX => 2,
            Axis::RightStickY => 3,
            Axis::LeftZ | Axis::RightZ => return None,
        };
        self.state.sticks.get(index)
    }

    pub fn value(&self, axis: Axis) -> f32 {
        self.axis_data(axis).map_or(0.0, AxisData::value)
    }
}
