# drop-core

Rust core for Drop-Monitor.

Owns:
- fixed units/format (`MB/s`, `GB`, RAM power-of-two ceiling)
- gauge scales (net 0..100 MB/s, disk 0..200 MB/s)
- hover policy (pure, tested)

Build/test:
```sh
cd core
cargo test
```
