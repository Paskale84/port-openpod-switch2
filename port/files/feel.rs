// SPDX-License-Identifier: GPL-3.0-or-later
//! Switch 2 port: what the hands feel in a race, and the look around with the right stick.
//!
//! Each hand has its own motor. A hit is felt in the hand of the side it comes from; one from the
//! front, by the corner that takes it; a landing in both. Grass and dirt are felt under the wheels
//! that are on them; skids, brakes and gear changes lightly in both hands.
//!
//! The stick looks behind when down and to the sides when left or right; let go, the view goes back
//! to the road. Only the picture turns: the race's own camera is not touched.

use std::f32::consts::{FRAC_PI_2, PI};
use std::sync::{Mutex, MutexGuard, PoisonError};

use glam::Vec3;
use open_pod_formats::car::Gear;
use open_pod_physics::{Car, CarSoundEvent};

use crate::session::View;

/// The strength of a hit that is felt at full.
const FULL_HIT: f32 = 10.0;
/// Below this a hit is only the car leaning on something.
const LEAST_HIT: f32 = 0.4;
/// How far the stick must go, and how fast the view follows it.
const STICK: f32 = 0.4;
const FOLLOW: f32 = 18.0;
/// The speed (units a second, about 100 km/h) from which the ground shakes at full.
const FAST: f32 = 28.0;

#[derive(Clone, Copy, Debug, Default, PartialEq)]
struct Shake {
    low: f32,
    high: f32,
}

/// A knock in one hand, for the seconds left.
#[derive(Clone, Copy, Debug, Default)]
struct Kick {
    shake: Shake,
    left: f32,
}

#[derive(Debug)]
struct Feel {
    /// The left hand's, the right hand's.
    kicks: [Kick; 2],
    ground: [Shake; 2],
    gear: Option<Gear>,
    turn: f32,
}

/// The players of this console.
const PLAYERS: usize = 2;

const STILL: Feel = Feel {
    kicks: [Kick {
        shake: Shake {
            low: 0.0,
            high: 0.0,
        },
        left: 0.0,
    }; 2],
    ground: [Shake {
        low: 0.0,
        high: 0.0,
    }; 2],
    gear: None,
    turn: 0.0,
};

static FEEL: Mutex<[Feel; PLAYERS]> = Mutex::new([STILL; PLAYERS]);

fn feel() -> MutexGuard<'static, [Feel; PLAYERS]> {
    FEEL.lock().unwrap_or_else(PoisonError::into_inner)
}

impl Kick {
    /// A lighter knock does not end a harder one.
    fn hit(&mut self, low: f32, high: f32, seconds: f32) {
        if self.left <= 0.0 || low >= self.shake.low {
            *self = Self {
                shake: Shake { low, high },
                left: seconds,
            };
        }
    }
}

impl Feel {
    /// A tick of the race of `dt` seconds, from the player's car.
    fn tick(&mut self, car: &Car, dt: f32) {
        for kick in &mut self.kicks {
            kick.left -= dt;
        }
        for (kick, knock) in self.kicks.iter_mut().zip(car.knocks) {
            let strength = knock.to_f32();
            if strength > LEAST_HIT {
                let k = (strength / FULL_HIT).min(1.0).sqrt();
                kick.hit(0.2 + 0.8 * k, 0.15 + 0.55 * k, 0.05 + 0.15 * k);
            }
        }
        for event in &car.sound_events {
            let (low, high, seconds) = match event {
                CarSoundEvent::Crash => (0.8, 0.5, 0.16),
                CarSoundEvent::CrashSoft => (0.45, 0.3, 0.09),
                _ => continue,
            };
            for kick in &mut self.kicks {
                kick.hit(low, high, seconds);
            }
        }
        if self.gear.is_some_and(|gear| gear != car.gear) {
            for kick in &mut self.kicks {
                kick.hit(0.4, 0.3, 0.06);
            }
        }
        self.gear = Some(car.gear);

        let speed = (car.vel.length().to_f32() / FAST).min(1.0);
        // The ground's bumps: from the car's place, so they come as fast as it goes.
        let bump = (car.pos.x.to_f32() * 1.7 + car.pos.y.to_f32() * 1.3).sin().abs();
        let wheels = &car.parts[..open_pod_physics::WHEELS];
        let skids = wheels.iter().any(|wheel| wheel.skid_hard);
        let slips = wheels.iter().any(|wheel| wheel.skid_light);
        let mut both = Shake::default();
        if speed > 0.05 {
            if skids {
                both.high += 0.4;
            } else if slips {
                both.high += 0.2;
            }
            if car.brake_timer.to_f32() > 0.0 {
                both.low += 0.12 * speed;
                both.high += 0.15 * speed;
            }
        }
        // Wheels 0 and 1 are the right ones, 2 and 3 the left ones; dirt, mud and grass are 1 to 3.
        for (ground, side) in self.ground.iter_mut().zip([&wheels[2..4], &wheels[0..2]]) {
            let soft = (side.iter())
                .filter(|wheel| wheel.on_ground && (1..=3).contains(&wheel.terrain))
                .count() as f32
                / 2.0;
            let rough = soft * speed;
            *ground = Shake {
                low: both.low + rough * (0.25 + 0.4 * bump),
                high: both.high + rough * 0.15,
            };
        }
    }

    /// What each hand gets now.
    fn hands(&self) -> [Shake; 2] {
        std::array::from_fn(|hand| {
            let (kick, ground) = (self.kicks[hand], self.ground[hand]);
            let knock = if kick.left > 0.0 {
                kick.shake
            } else {
                Shake::default()
            };
            Shake {
                low: (knock.low + ground.low).min(1.0),
                high: (knock.high + ground.high).min(1.0),
            }
        })
    }

    /// The view's turn, to the right positive, follows the stick (up and right positive).
    fn look(&mut self, (x, y): (f32, f32), seconds: f32) {
        let want = if x.hypot(y) < STICK {
            0.0
        } else if x.abs() >= y.abs() {
            FRAC_PI_2.copysign(x)
        } else if y < 0.0 {
            PI
        } else {
            0.0
        };
        let to_go = wrap(want - self.turn);
        self.turn = wrap(self.turn + to_go * (1.0 - (-FOLLOW * seconds.min(0.1)).exp()));
        if want == 0.0 && self.turn.abs() < 0.002 {
            self.turn = 0.0;
        }
    }
}

fn wrap(angle: f32) -> f32 {
    (angle + PI).rem_euclid(2.0 * PI) - PI
}

/// The view turned about `pivot`, the car: to the right by `turn`, in POD axes (Z up). To the
/// sides the camera comes a little nearer, for the walls there.
fn turned(view: &View, pivot: Vec3, turn: f32) -> View {
    let (sin, cos) = (-turn).sin_cos();
    let spin = |v: Vec3| Vec3::new(v.x * cos - v.y * sin, v.x * sin + v.y * cos, v.z);
    let nearer = 1.0 - 0.3 * turn.sin().abs();
    let arm = view.pos - pivot;
    let arm = Vec3::new(arm.x * nearer, arm.y * nearer, arm.z);
    View {
        pos: pivot + spin(arm),
        right: spin(view.right),
        forward: spin(view.forward),
        up: spin(view.up),
    }
}

/// A tick of the race: from the session, for a player's own car.
pub(crate) fn tick(player: usize, car: &Car) {
    if let Some(feel) = feel().get_mut(player) {
        feel.tick(car, open_pod_physics::TICK_DT.to_f32());
    }
}

/// A frame of the race for a player: the stick read, the motors told. `driving` ends when the race
/// is over for them.
pub(crate) fn frame(player: usize, stick: (f32, f32), seconds: f32, driving: bool) {
    let hands = {
        let mut all = feel();
        let Some(feel) = all.get_mut(player) else {
            return;
        };
        feel.look(if driving { stick } else { (0.0, 0.0) }, seconds);
        if driving {
            feel.hands()
        } else {
            [Shake::default(); 2]
        }
    };
    send(player, hands);
}

/// Out of the race, or its pause: still hands, and the view on the road; each controller is its
/// player's again.
pub(crate) fn stop() {
    *feel() = [STILL; PLAYERS];
    for player in 0..PLAYERS {
        send(player, [Shake::default(); 2]);
    }
    gilrs::racing(0);
}

/// A player's view as their stick turns it about the car.
pub(crate) fn looked(player: usize, view: View, pivot: Vec3) -> View {
    match feel().get(player).map(|feel| feel.turn) {
        Some(turn) if turn != 0.0 => turned(&view, pivot, turn),
        _ => view,
    }
}

#[cfg(not(test))]
fn send(player: usize, [left, right]: [Shake; 2]) {
    #[allow(unsafe_code)]
    unsafe extern "C" {
        fn nx_rumble(player: i32, left_low: f32, left_high: f32, right_low: f32, right_high: f32);
    }
    // SAFETY: source/pad.c; five numbers.
    #[allow(unsafe_code)]
    unsafe {
        nx_rumble(player as i32, left.low, left.high, right.low, right.high);
    }
}

#[cfg(test)]
fn send(_player: usize, _hands: [Shake; 2]) {}
