use std::env;

#[derive(Clone, Debug)]
pub struct Config {
    pub stats_interval_ms: u64,
    pub frame_interval_ms: u64,
    pub pointer_poll_ms: u64,
    pub peek_px: i32,
    pub edge_margin_px: i32,
    pub reveal_duration_s: f64,
    pub hide_duration_s: f64,
    pub hide_grace_s: f64,
    pub reveal_cooldown_s: f64,
    pub reveal_abort_s: f64,
    pub intro_delay_ms: u64,
    pub intro_visible_ms: u64,
    pub gauge_ease: f64,
    pub gauge_snap: f64,
    pub debug: bool,
}

impl Default for Config {
    fn default() -> Self {
        Self {
            stats_interval_ms: 850,
            frame_interval_ms: 16,
            pointer_poll_ms: 80,
            peek_px: 14,
            edge_margin_px: 0,
            reveal_duration_s: 0.40,
            hide_duration_s: 0.34,
            hide_grace_s: 0.80,
            reveal_cooldown_s: 0.30,
            reveal_abort_s: 0.12,
            intro_delay_ms: 80,
            intro_visible_ms: 1600,
            gauge_ease: 0.035,
            gauge_snap: 0.0004,
            debug: false,
        }
    }
}

fn parse_u64(v: Option<String>, d: u64) -> u64 { v.and_then(|x| x.trim().parse().ok()).unwrap_or(d) }
fn parse_i32(v: Option<String>, d: i32) -> i32 { v.and_then(|x| x.trim().parse().ok()).unwrap_or(d) }
fn parse_f64(v: Option<String>, d: f64) -> f64 { v.and_then(|x| x.trim().parse().ok()).unwrap_or(d) }
fn parse_bool(v: Option<String>, d: bool) -> bool {
    match v {
        Some(x) => matches!(x.trim().to_lowercase().as_str(), "1"|"true"|"yes"|"on"),
        None => d,
    }
}

impl Config {
    pub fn from_env() -> Self { Self::from_lookup(|k| env::var(k).ok()) }

    pub fn from_lookup<F>(get: F) -> Self
    where F: Fn(&str) -> Option<String> {
        let d = Self::default();
        Self {
            stats_interval_ms: parse_u64(get("SYSMON_STATS_INTERVAL_MS"), d.stats_interval_ms),
            frame_interval_ms: d.frame_interval_ms,
            pointer_poll_ms: parse_u64(get("SYSMON_POINTER_POLL_MS"), d.pointer_poll_ms),
            peek_px: parse_i32(get("SYSMON_PEEK_PX"), d.peek_px),
            edge_margin_px: parse_i32(get("SYSMON_EDGE_MARGIN_PX"), d.edge_margin_px),
            reveal_duration_s: d.reveal_duration_s,
            hide_duration_s: d.hide_duration_s,
            hide_grace_s: parse_f64(get("SYSMON_HIDE_GRACE_S"), d.hide_grace_s),
            reveal_cooldown_s: parse_f64(get("SYSMON_REVEAL_COOLDOWN_S"), d.reveal_cooldown_s),
            reveal_abort_s: d.reveal_abort_s,
            intro_delay_ms: d.intro_delay_ms,
            intro_visible_ms: d.intro_visible_ms,
            gauge_ease: d.gauge_ease,
            gauge_snap: d.gauge_snap,
            debug: parse_bool(get("SYSMON_DEBUG"), d.debug),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn defaults_stable() {
        let c = Config::default();
        assert_eq!(c.hide_grace_s, 0.8);
        assert_eq!(c.peek_px, 14);
        assert_eq!(c.stats_interval_ms, 850);
    }
    #[test] fn env_lookup_overrides_and_fallback() {
        let c = Config::from_lookup(|k| match k {
            "SYSMON_HIDE_GRACE_S" => Some("1.2".into()),
            "SYSMON_PEEK_PX" => Some("20".into()),
            "SYSMON_DEBUG" => Some("true".into()),
            "SYSMON_STATS_INTERVAL_MS" => Some("bad".into()),
            _ => None,
        });
        assert_eq!(c.hide_grace_s, 1.2);
        assert_eq!(c.peek_px, 20);
        assert!(c.debug);
        assert_eq!(c.stats_interval_ms, 850); // bad -> fallback
    }
}
