use drop_core::{Config, SystemSampler};

fn main() {
    let _cfg = Config::from_env_with_dotenv();
    let mut s = SystemSampler::new();
    std::thread::sleep(std::time::Duration::from_millis(500));
    let snap = s.snapshot();
    println!("{}", serde_json::to_string_pretty(&snap).unwrap());
}
