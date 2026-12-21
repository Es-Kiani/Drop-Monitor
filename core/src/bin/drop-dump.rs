use drop_core::{Config, SystemSampler};
use serde::Serialize;

#[derive(Serialize)]
struct Snapshot {
    cpu_percent: f64,
    cpu_cores: usize,
    cpu_label: String,
    ram_percent: f64,
    ram_label: String,
    ram_total_bytes: u64,
    ram_scale_bytes: u64,
    gpu_available: bool,
    gpu_percent: f64,
    gpu_label: String,
    net_down_bps: f64,
    net_up_bps: f64,
    net_down: String,
    net_up: String,
    disk_read_bps: f64,
    disk_write_bps: f64,
    disk_label: String,
}

fn main() {
    let _cfg = Config::from_env();
    let mut s = SystemSampler::new();
    // second sample for rates
    std::thread::sleep(std::time::Duration::from_millis(500));
    let cpu = s.sample_cpu();
    let mem = s.sample_memory();
    let gpu = s.sample_gpu();
    let (net, disk) = s.sample_network_and_disk();
    let snap = Snapshot {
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
        disk_read_bps: disk.read_bps,
        disk_write_bps: disk.write_bps,
        disk_label: disk.label,
    };
    println!("{}", serde_json::to_string_pretty(&snap).unwrap());
}
