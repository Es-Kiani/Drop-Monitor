use crate::config::Config;

#[derive(Clone, Copy, Debug)]
pub struct PointerSample {
    pub x: Option<i32>,
    pub y: Option<i32>,
    pub inside: bool,
    pub trusted: bool,
    pub timestamp: f64,
}

pub struct HoverController {
    cfg: Config,
    last_inside: Option<f64>,
    last_hide: f64,
    hold_until: f64,
    trusted_seen: bool,
    inside: bool,
}

impl HoverController {
    pub fn new(cfg: Config) -> Self {
        Self { cfg, last_inside: None, last_hide: 0.0, hold_until: 0.0, trusted_seen: false, inside: false }
    }
    pub fn inside(&self) -> bool { self.inside }
    pub fn trusted_source_seen(&self) -> bool { self.trusted_seen }
    pub fn reset(&mut self, now: f64) { *self = Self { cfg: self.cfg.clone(), last_hide: now, ..Self::new(self.cfg.clone()) }; self.last_inside=None; self.hold_until=0.0; self.trusted_seen=false; self.inside=false; }
    pub fn note_hide(&mut self, now: f64) { self.last_hide = now; }
    pub fn hold_until(&mut self, t: f64) { self.hold_until = t; }
    pub fn release_hold(&mut self) { self.hold_until = 0.0; }
    pub fn reveal_allowed(&self, now: f64) -> bool { now - self.last_hide >= self.cfg.reveal_cooldown_s }

    pub fn note_motion_inside(&mut self, now: f64) {
        if !self.trusted_seen { self.last_inside = Some(now); }
    }

    pub fn update(&mut self, s: PointerSample) -> bool {
        self.inside = s.inside;
        if s.trusted { self.trusted_seen = true; }
        if s.timestamp < self.hold_until { return true; }
        if s.inside {
            if s.trusted || !self.trusted_seen { self.last_inside = Some(s.timestamp); }
        }
        match self.last_inside {
            Some(t) => (s.timestamp - t) < self.cfg.hide_grace_s,
            None => false,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn s(ts:f64, inside:bool, trusted:bool)->PointerSample{ PointerSample{x:Some(0),y:Some(0),inside,trusted,timestamp:ts} }
    #[test] fn stays_open_while_inside(){
        let mut c = HoverController::new(Config::default());
        for i in 0..100 { assert!(c.update(s(i as f64*0.1, true, true))); }
    }
    #[test] fn closes_after_grace(){
        let mut c = HoverController::new(Config::default());
        assert!(c.update(s(1.0,true,true)));
        assert!(c.update(s(1.7,false,true)));
        assert!(!c.update(s(1.85,false,true)));
    }
    #[test] fn stale_untrusted_cannot_pin(){
        let mut c = HoverController::new(Config::default());
        assert!(c.update(s(1.0,true,true)));
        for i in 0..20 {
            let ts = 1.1 + i as f64*0.1;
            let r = c.update(s(ts,true,false));
            assert_eq!(r, (ts-1.0) < 0.8, "ts={ts}");
        }
        assert!(!c.update(s(50.0,true,false)));
    }
    #[test] fn no_trusted_source_keeps_working(){
        let mut c = HoverController::new(Config::default());
        assert!(c.update(s(1.0,true,false)));
        assert!(c.update(s(1.5,true,false)));
        assert!(c.update(s(2.2,false,false)));
        assert!(!c.update(s(2.4,false,false)));
    }
}
