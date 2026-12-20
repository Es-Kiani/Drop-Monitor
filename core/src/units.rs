pub const NET_SATURATION_BPS: f64 = 100.0 * 1024.0 * 1024.0; // 0..100 MB/s
pub const DISK_SATURATION_BPS: f64 = 200.0 * 1024.0 * 1024.0; // 0..200 MB/s
const BYTES_PER_MB: f64 = 1024.0 * 1024.0;
const BYTES_PER_GB: f64 = 1024.0 * 1024.0 * 1024.0;

pub fn clamp01(v: f64) -> f64 { v.max(0.0).min(1.0) }

/// Fixed MB/s number (no unit suffix). UI appends "  MB/s" once.
pub fn format_mbps(bytes_per_sec: f64) -> String {
    format!("{:.2}", bytes_per_sec.max(0.0) / BYTES_PER_MB)
}

/// Fixed GB number (no unit suffix).
pub fn format_gb(num_bytes: f64) -> String {
    format!("{:.2}", num_bytes.max(0.0) / BYTES_PER_GB)
}

/// Real total rounded up to power-of-two (standard RAM size ceiling).
pub fn ram_scale_bytes(total_bytes: u64) -> u64 {
    if total_bytes == 0 { return 1; }
    // smallest power of two >= total_bytes
    let v = total_bytes - 1;
    1u64 << (64 - v.leading_zeros() as u32)
}

pub fn ram_label(used_bytes: u64, scale_bytes: u64) -> String {
    format!("{:.1}/{:.1}  GB", used_bytes as f64 / BYTES_PER_GB, scale_bytes as f64 / BYTES_PER_GB)
}

pub fn gpu_label(used_bytes: u64, total_bytes: u64) -> String {
    format!("{}/{}  GB", format_gb(used_bytes as f64), format_gb(total_bytes as f64))
}

pub fn disk_label(read_bps: f64, write_bps: f64) -> String {
    format!("R {}  W {}  MB/s", format_mbps(read_bps), format_mbps(write_bps))
}

#[cfg(test)]
mod tests {
    use super::*;
    const MIB: f64 = 1024.0 * 1024.0;
    const GIB: u64 = 1024 * 1024 * 1024;

    #[test] fn net_fixed() {
        assert_eq!(format_mbps(0.0), "0.00");
        assert_eq!(format_mbps(12.4 * MIB), "12.40");
    }
    #[test] fn gpu_20mb_is_0_02() { assert_eq!(format_gb(20.0 * MIB), "0.02"); }
    #[test] fn ram_ceiling_pow2() {
        assert_eq!(ram_scale_bytes((31.4 * GIB as f64) as u64), 32 * GIB);
        assert_eq!(ram_scale_bytes(32 * GIB), 32 * GIB);
        assert_eq!(ram_scale_bytes((15.6 * GIB as f64) as u64), 16 * GIB);
    }
    #[test] fn ram_label_fmt() { assert_eq!(ram_label(16*GIB, 32*GIB), "16.0/32.0  GB"); }
    #[test] fn disk_fmt() { assert_eq!(disk_label(1.0*MIB, 0.0), "R 1.00  W 0.00  MB/s"); }
}
