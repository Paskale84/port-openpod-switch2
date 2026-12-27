// SPDX-License-Identifier: GPL-3.0-or-later
//! Switch 2 port: no internet races; hosting gives no ticket and joining fails.
use std::io;
use std::net::{Ipv6Addr, SocketAddr};

use open_pod_net::Datagrams;

/// Whether iroh's relays help.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Relays {
    /// Public relays.
    N0,
    /// Direct addresses only.
    Off,
}

/// A host's ticket.
#[derive(Clone, Debug)]
pub struct Ticket;

impl Ticket {
    /// Never comes.
    #[must_use]
    pub fn get(&self) -> Option<String> {
        None
    }
}

/// The internet link, not available.
#[derive(Debug)]
pub struct Internet;

#[allow(missing_docs, clippy::missing_errors_doc)]
impl Internet {
    #[must_use]
    pub fn host(_relays: Relays) -> Self {
        Self
    }
    pub fn join(_ticket: &str, _relays: Relays) -> io::Result<(Self, SocketAddr)> {
        Err(io::Error::new(io::ErrorKind::Unsupported, "no internet races on this build"))
    }
    #[must_use]
    pub fn is_ticket(_text: &str) -> bool {
        false
    }
    #[must_use]
    pub fn ticket(&self) -> Option<String> {
        None
    }
    #[must_use]
    pub fn ticket_handle(&self) -> Ticket {
        Ticket
    }
}

impl Datagrams for Internet {
    fn send_to(&self, _bytes: &[u8], _to: SocketAddr) -> io::Result<()> {
        Ok(())
    }
    fn recv_from(&mut self, _buffer: &mut [u8]) -> io::Result<Option<(usize, SocketAddr)>> {
        Ok(None)
    }
    fn local_addr(&self) -> io::Result<SocketAddr> {
        Ok(SocketAddr::from((Ipv6Addr::UNSPECIFIED, 0)))
    }
}
