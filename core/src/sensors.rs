use crate::units::{self, clamp01, format_mbps, ram_label, gpu_label, disk_label, NET_SATURATION_BPS, DISK_SATURATION_BPS};
use std::time::Instant;

#[derive(Clone, Debug)]
pub struct CpuSample { pub percent: f64, pub cores: usize }
impl CpuSample { pub fn label(&self) -> String { format!("{} cores", self.cores) } }

#[derive(Clone, Debug)]
pub struct MemorySample { pub percent: f64, pub used_bytes: u64, pub total_bytes: u64, pub scale_bytes: u64 }
impl MemorySample {
    pub fn label(&self) -> String { ram_label(self.used_bytes, self.scale_bytes) }
}

#[derive(Clone, Debug)]
pub struct GpuSample { pub available: bool, pub percent: f64, pub label: String }
impl Default for GpuSample { fn default() -> Self { Self { available:false, percent:0.0, label:"N/A".into() } } }

#[derive(Clone, Debug)]
pub struct NetworkSample { pub down_bps: f64, pub up_bps: f64, pub down_frac: f64, pub up_frac: f64 }
impl NetworkSample {
    pub fn down_rate(&self) -> String { format_mbps(self.down_bps) }
    pub fn up_rate(&self) -> String { format_mbps(self.up_bps) }
}

#[derive(Clone, Debug)]
pub struct DiskSample { pub read_bps: f64, pub write_bps: f64, pub activity_frac: f64, pub label: String }

#[derive(Clone, Debug, serde::Serialize)]
pub struct Snapshot {
    pub cpu_percent: f64,
    pub cpu_cores: usize,
    pub cpu_label: String,
    pub ram_percent: f64,
    pub ram_label: String,
    pub ram_total_bytes: u64,
    pub ram_scale_bytes: u64,
    pub gpu_available: bool,
    pub gpu_percent: f64,
    pub gpu_label: String,
    pub net_down_bps: f64,
    pub net_up_bps: f64,
    pub net_down: String,
    pub net_up: String,
    pub net_down_frac: f64,
    pub net_up_frac: f64,
    pub disk_read_bps: f64,
    pub disk_write_bps: f64,
    pub disk_activity_frac: f64,
    pub disk_label: String,
}

fn read_file(path: &str) -> Option<String> { std::fs::read_to_string(path).ok() }

fn cpu_totals() -> Option<(u64,u64)> {
    // /proc/stat first line: cpu user nice system idle iowait irq softirq steal ...
    let s = read_file("/proc/stat")?;
    let line = s.lines().next()?;
    let parts: Vec<u64> = line.split_whitespace().skip(1).filter_map(|x| x.parse().ok()).collect();
    if parts.len() < 4 { return None; }
    let idle = parts.get(3).copied().unwrap_or(0) + parts.get(4).copied().unwrap_or(0); // idle+iowait
    let total: u64 = parts.iter().sum();
    Some((idle, total))
}

fn meminfo() -> Option<(u64,u64)> { // (total, available) bytes
    let s = read_file("/proc/meminfo")?;
    let mut total: u64 = 0; let mut avail: u64 = 0;
    for line in s.lines() {
        if let Some(v) = line.strip_prefix("MemTotal:") { total = v.split_whitespace().next()?.parse::<u64>().ok()? * 1024; }
        else if let Some(v) = line.strip_prefix("MemAvailable:") { avail = v.split_whitespace().next()?.parse::<u64>().ok()? * 1024; }
    }
    if total == 0 { None } else { Some((total, avail)) }
}

fn net_totals() -> (u64,u64) {
    // /proc/net/dev
    let mut rx: u64 = 0; let mut tx: u64 = 0;
    if let Some(s) = read_file("/proc/net/dev") {
        for line in s.lines().skip(2) {
            let parts: Vec<&str> = line.split(':').collect();
            if parts.len() != 2 { continue; }
            let iface = parts[0].trim();
            if iface == "lo" { continue; }
            let cols: Vec<u64> = parts[1].split_whitespace().filter_map(|x| x.parse().ok()).collect();
            if cols.len() >= 16 { rx += cols[0]; tx += cols[8]; }
        }
    }
    (rx, tx)
}

fn disk_totals() -> (u64,u64,u64) {
    // /proc/diskstats: sectors read (2) sectors written (6) io_ticks (9) - field indexes after name
    let mut read_sectors: u64 = 0; let mut write_sectors: u64 = 0; let mut io_ms: u64 = 0;
    if let Some(s) = read_file("/proc/diskstats") {
        for line in s.lines() {
            let cols: Vec<&str> = line.split_whitespace().collect();
            if cols.len() < 14 { continue; }
            let name = cols[2];
            // skip loops/ram/partitions (simple heuristic: ends with digit but nvme/nvme0n1p1; keep whole disks)
            if name.starts_with("loop") || name.starts_with("ram") { continue; }
            // count only whole disks (sdX, nvme0n1, vdX, mmcblk0) - skip partitions
            let dominated = (name.starts_with("sd") || name.starts_with("vd") || name.starts_with("hd")) && name.chars().last().unwrap().is_ascii_digit();
            let nvme_part = name.starts_with("nvme") && name.contains('p');
            let mmc_part = name.starts_with("mmcblk") && name.contains('p');
            if dominated || nvme_part || mmc_part { continue; }
            let sr: u64 = cols[5].parse().unwrap_or(0);
            let sw: u64 = cols[9].parse().unwrap_or(0);
            let ios: u64 = cols[12].parse().unwrap_or(0);
            read_sectors += sr; write_sectors += sw; io_ms += ios;
        }
    }
    (read_sectors * 512, write_sectors * 512, io_ms)
}

pub struct SystemSampler {
    last_ts: Instant,
    last_cpu: Option<(u64,u64)>,
    last_net: (u64,u64),
    last_disk: (u64,u64,u64),
}

impl Default for SystemSampler { fn default() -> Self { Self::new() } }

impl SystemSampler {
    pub fn new() -> Self {
        let mut s = Self { last_ts: Instant::now(), last_cpu: cpu_totals(), last_net: net_totals(), last_disk: disk_totals() };
        // prime cpu
        std::thread::sleep(std::time::Duration::from_millis(60));
        let now = cpu_totals();
        s.last_cpu = now;
        s.last_ts = Instant::now();
        s
    }

    pub fn sample_cpu(&mut self) -> CpuSample {
        let cores = std::thread::available_parallelism().map(|n| n.get()).unwrap_or(1);
        let now = cpu_totals();
        let percent = match (self.last_cpu, now) {
            (Some((i0,t0)), Some((i1,t1))) => {
                let dt = t1.saturating_sub(t0);
                let di = i1.saturating_sub(i0);
                if dt == 0 { 0.0 } else { (1.0 - (di as f64 / dt as f64)) * 100.0 }
            }
            _ => 0.0
        };
        if now.is_some() { self.last_cpu = now; }
        CpuSample { percent: percent.clamp(0.0, 100.0), cores }
    }

    pub fn sample_memory(&self) -> MemorySample {
        let (total, avail) = meminfo().unwrap_or((0,0));
        let used = total.saturating_sub(avail);
        let scale = units::ram_scale_bytes(total);
        let percent = clamp01(if scale == 0 { 0.0 } else { used as f64 / scale as f64 }) * 100.0;
        MemorySample { percent, used_bytes: used, total_bytes: total, scale_bytes: scale }
    }

    pub fn sample_gpu(&self) -> GpuSample {
        // nvidia-smi first
        if let Ok(out) = std::process::Command::new("nvidia-smi")
            .args(["--query-gpu=utilization.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"])
            .output() {
            if out.status.success() {
                let s = String::from_utf8_lossy(&out.stdout);
                if let Some(line) = s.lines().next() {
                    let parts: Vec<String> = line.split(',').map(|p| p.trim().to_string()).collect();
                    if parts.len() >= 3 {
                        let util = parts[0].parse::<f64>().unwrap_or(0.0).clamp(0.0,100.0);
                        let used_mib = parts[1].parse::<f64>().unwrap_or(0.0);
                        let total_mib = parts[2].parse::<f64>().unwrap_or(0.0);
                        let used = (used_mib * 1024.0 * 1024.0) as u64;
                        let total = (total_mib * 1024.0 * 1024.0) as u64;
                        return GpuSample { available:true, percent:util, label: gpu_label(used,total) };
                    }
                }
            }
        }
        // AMD sysfs
        if let Ok(entries) = std::fs::read_dir("/sys/class/drm") {
            for e in entries.flatten() {
                let name = e.file_name(); let name = name.to_string_lossy();
                if !name.starts_with("card") || name.contains('-') { continue; }
                let dev = e.path().join("device");
                let busy = dev.join("gpu_busy_percent");
                if let Some(v) = read_file(busy.to_str().unwrap_or("")) {
                    let util = v.trim().parse::<f64>().unwrap_or(0.0).clamp(0.0,100.0);
                    let used = read_file(dev.join("mem_info_vram_used").to_str().unwrap_or("")).and_then(|x| x.trim().parse::<u64>().ok());
                    let total = read_file(dev.join("mem_info_vram_total").to_str().unwrap_or("")).and_then(|x| x.trim().parse::<u64>().ok());
                    let label = match (used,total) { (Some(u),Some(t)) => gpu_label(u,t), _ => "active".into() };
                    return GpuSample { available:true, percent:util, label };
                }
            }
        }
        GpuSample::default()
    }

    pub fn sample_network_and_disk(&mut self) -> (NetworkSample, DiskSample) {
        let now = Instant::now();
        let dt = now.duration_since(self.last_ts).as_secs_f64().max(0.2);
        self.last_ts = now;

        let (rx,tx) = net_totals();
        let (lrx,ltx) = self.last_net; self.last_net = (rx,tx);
        let down = (rx.saturating_sub(lrx)) as f64 / dt;
        let up = (tx.saturating_sub(ltx)) as f64 / dt;
        let net = NetworkSample {
            down_bps: down, up_bps: up,
            down_frac: clamp01(down / NET_SATURATION_BPS),
            up_frac: clamp01(up / NET_SATURATION_BPS),
        };

        let (r,w,io) = disk_totals();
        let (lr,lw,lio) = self.last_disk; self.last_disk = (r,w,io);
        let read_bps = (r.saturating_sub(lr)) as f64 / dt;
        let write_bps = (w.saturating_sub(lw)) as f64 / dt;
        let busy_frac = clamp01((io.saturating_sub(lio)) as f64 / (dt * 1000.0));
        let throughput_frac = clamp01(read_bps.max(write_bps) / DISK_SATURATION_BPS);
        let activity = if io != lio { busy_frac.max(throughput_frac) } else { throughput_frac };
        let disk = DiskSample { read_bps, write_bps, activity_frac: activity, label: disk_label(read_bps, write_bps) };
        (net, disk)
    }

    pub fn snapshot(&mut self) -> Snapshot {
        let cpu = self.sample_cpu();
        let mem = self.sample_memory();
        let gpu = self.sample_gpu();
        let (net, disk) = self.sample_network_and_disk();
        Snapshot {
            cpu_percent: cpu.percent,
            cpu_cores: cpu.cores,
            cpu_label: cpu.label(),
            ram_percent: mem.percent,
            ram_label: mem.label(),
            ram_total_bytes: mem.total_bytes,
            ram_scale_bytes: mem.scale_bytes,
            gpu_available: gpu.available,
            gpu_percent: gpu.percent,
            gpu_label: gpu.label,
            net_down_bps: net.down_bps,
            net_up_bps: net.up_bps,
            net_down: format!("{}  MB/s", net.down_rate()),
            net_up: format!("{}  MB/s", net.up_rate()),
            net_down_frac: net.down_frac,
            net_up_frac: net.up_frac,
            disk_read_bps: disk.read_bps,
            disk_write_bps: disk.write_bps,
            disk_activity_frac: disk.activity_frac,
            disk_label: disk.label,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn sampler_runs() {
        let mut s = SystemSampler::new();
        let cpu = s.sample_cpu(); assert!(cpu.cores >= 1);
        let mem = s.sample_memory(); assert!(mem.scale_bytes >= mem.total_bytes);
        let (_n,_d) = s.sample_network_and_disk();
    }
}
