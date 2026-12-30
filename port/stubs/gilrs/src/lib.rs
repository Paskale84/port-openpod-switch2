//! The part of gilrs that open-pod uses, on top of libnx's pads: two players' controllers, the first
//! always there. Buttons are mapped by their printed names, so the Switch's A confirms.
use std::collections::VecDeque;

unsafe extern "C" {
    /// Writes two players' button bits (libnx's) and sticks, four numbers each (-32767..32767, up
    /// positive), and returns how many of them have a controller. `race` is how many race, 0 in the
    /// menus: one alone has every controller.
    fn nx_pads(race: i32, buttons: *mut u64, sticks: *mut i32) -> i32;
}

static RACING: std::sync::atomic::AtomicI32 = std::sync::atomic::AtomicI32::new(0);

/// How many players race here, 0 in the menus: one alone has every controller.
pub fn racing(players: i32) {
    RACING.store(players, std::sync::atomic::Ordering::Relaxed);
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
    states: [State; 2],
    second: bool,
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
        let race = RACING.load(std::sync::atomic::Ordering::Relaxed);
        let (mut buttons, mut sticks) = ([0_u64; 2], [0_i32; 8]);
        // SAFETY: nx_pads writes two and eight values.
        let count = unsafe { nx_pads(race, buttons.as_mut_ptr(), sticks.as_mut_ptr()) };
        let second = count > 1;
        for player in 0..2 {
            let id = GamepadId(player);
            if player == 1 && second && !self.second {
                self.second = true;
                self.events.push_back(Event {
                    id,
                    event: EventType::Connected,
                });
            }
            self.read_pad(id, buttons[player], &sticks[4 * player..4 * player + 4]);
        }
        if self.second && !second {
            self.second = false;
            self.events.push_back(Event {
                id: GamepadId(1),
                event: EventType::Disconnected,
            });
        }
    }

    fn read_pad(&mut self, id: GamepadId, bits: u64, sticks: &[i32]) {
        let state = &mut self.states[id.0];
        for (index, &button) in BUTTONS.iter().enumerate() {
            let mask = 1_u64 << index;
            let (now, before) = (bits & mask != 0, state.bits & mask != 0);
            state.buttons[index] = ButtonData(if now { 1.0 } else { 0.0 });
            if now != before {
                let code = Code(index as u8);
                let event = if now {
                    EventType::ButtonPressed(button, code)
                } else {
                    EventType::ButtonReleased(button, code)
                };
                self.events.push_back(Event { id, event });
            }
        }
        state.bits = bits;
        for (data, &value) in state.sticks.iter_mut().zip(sticks) {
            *data = AxisData((value as f32 / 32767.0).clamp(-1.0, 1.0));
        }
    }

    pub fn gamepad(&self, id: GamepadId) -> Gamepad<'_> {
        Gamepad {
            id,
            state: &self.states[id.0.min(1)],
        }
    }

    pub fn gamepads(&self) -> impl Iterator<Item = (GamepadId, Gamepad<'_>)> {
        (0..if self.second { 2 } else { 1 }).map(|k| (GamepadId(k), self.gamepad(GamepadId(k))))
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

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn two_pads_have_their_own_buttons() {
        let mut gilrs = Gilrs::default();
        gilrs.second = true;
        gilrs.read_pad(GamepadId(1), 1, &[32767, 0, 0, 0]);
        let pads: Vec<_> = gilrs.gamepads().map(|(_, pad)| pad).collect();
        assert_eq!(pads.len(), 2);
        assert!(!pads[0].is_pressed(Button::South) && pads[1].is_pressed(Button::South));
        assert!(pads[1].value(Axis::LeftStickX) > 0.99);
        assert_eq!(gilrs.events.len(), 1);
        assert_eq!(gilrs.events[0].id, GamepadId(1));
    }
}
