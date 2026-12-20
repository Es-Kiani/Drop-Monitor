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
        }
    }
}
