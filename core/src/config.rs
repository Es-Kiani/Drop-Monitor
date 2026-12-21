use std::env;
use std::fs;
use std::path::Path;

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
    pub monitor: String,
}

impl Default for Config {
    fn default() -> Self {
        Self {
            stats_interval_ms: 850,
            frame_interval_ms: 16,
            pointer_poll_ms: 80,
            peek_px: 14,
            edge_margin_px: 0,
            reveal_duration_s: 0.55,
            hide_duration_s: 0.50,
            hide_grace_s: 1.00,
            reveal_cooldown_s: 0.30,
            reveal_abort_s: 0.12,
            intro_delay_ms: 80,
            intro_visible_ms: 1600,
            gauge_ease: 0.035,
            gauge_snap: 0.0004,
            debug: false,
            monitor: "primary".into(),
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

fn parse_dotenv(text: &str) -> std::collections::BTreeMap<String, String> {
    let mut map = std::collections::BTreeMap::new();
    for raw in text.lines() {
        let mut line = raw.trim().to_string();
        if line.is_empty() || line.starts_with('#') { continue; }
        if line.to_lowercase().starts_with("export ") { line = line[7..].trim().to_string(); }
        let Some((k,v)) = line.split_once('=') else { continue; };
        let key = k.trim().to_string();
        let mut val = v.trim().to_string();
        if val.len() >= 2 {
            let bytes = val.as_bytes();
            let first = bytes[0] as char;
            let last = bytes[bytes.len()-1] as char;
            if (first == '"' && last == '"') || (first == '\'' && last == '\'') {
                val = val[1..val.len()-1].to_string();
            }
        }
        if !key.is_empty() { map.insert(key, val); }
    }
    map
}

/// Load .env into process env (does not override existing vars). Missing file is ignored.
pub fn load_dotenv(path: Option<&Path>) -> std::collections::BTreeMap<String, String> {
    let p = path.map(|p| p.to_path_buf()).unwrap_or_else(|| std::env::current_dir().unwrap_or_default().join(".env"));
    let Ok(text) = fs::read_to_string(&p) else { return std::collections::BTreeMap::new(); };
    let map = parse_dotenv(&text);
    for (k,v) in &map {
        if env::var_os(k).is_none() { unsafe { env::set_var(k, v); } }
    }
    map
}

impl Config {
    pub fn from_env() -> Self { Self::from_lookup(|k| env::var(k).ok()) }

    /// Load .env (if present) then read config from env. Real env vars win.
    pub fn from_env_with_dotenv() -> Self {
        let _ = load_dotenv(None);
        Self::from_env()
    }

    pub fn from_lookup<F>(get: F) -> Self
    where F: Fn(&str) -> Option<String> {
        let d = Self::default();
        Self {
            stats_interval_ms: parse_u64(get("SYSMON_STATS_INTERVAL_MS"), d.stats_interval_ms),
            frame_interval_ms: parse_u64(get("SYSMON_FRAME_INTERVAL_MS"), d.frame_interval_ms),
            pointer_poll_ms: parse_u64(get("SYSMON_POINTER_POLL_MS"), d.pointer_poll_ms),
            peek_px: parse_i32(get("SYSMON_PEEK_PX"), d.peek_px),
            edge_margin_px: parse_i32(get("SYSMON_EDGE_MARGIN_PX"), d.edge_margin_px),
            reveal_duration_s: parse_f64(get("SYSMON_REVEAL_DURATION_S"), d.reveal_duration_s),
            hide_duration_s: parse_f64(get("SYSMON_HIDE_DURATION_S"), d.hide_duration_s),
            hide_grace_s: parse_f64(get("SYSMON_HIDE_GRACE_S"), d.hide_grace_s),
            reveal_cooldown_s: parse_f64(get("SYSMON_REVEAL_COOLDOWN_S"), d.reveal_cooldown_s),
            reveal_abort_s: d.reveal_abort_s,
            intro_delay_ms: d.intro_delay_ms,
            intro_visible_ms: d.intro_visible_ms,
            gauge_ease: d.gauge_ease,
            gauge_snap: d.gauge_snap,
            debug: parse_bool(get("SYSMON_DEBUG"), d.debug),
            monitor: get("SYSMON_MONITOR").unwrap_or(d.monitor),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn defaults_stable() {
        let c = Config::default();
        assert_eq!(c.hide_grace_s, 1.0);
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

    #[test] fn dotenv_parse_basic() {
        let map = super::parse_dotenv("A=1\n#c\nexport B = two\nC='x y'\nD=\"z\"\n");
        assert_eq!(map.get("A").unwrap(), "1");
        assert_eq!(map.get("B").unwrap(), "two");
        assert_eq!(map.get("C").unwrap(), "x y");
        assert_eq!(map.get("D").unwrap(), "z");
    }
}
