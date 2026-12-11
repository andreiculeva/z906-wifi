# Firmware binaries

| File | Use |
|---|---|
| `z906_esp32_vX.Y.Z_full.bin` | First flash over USB, at address `0x0`. Erases everything, including saved Wi-Fi. |
| `z906_esp32_vX.Y.Z_ota.bin` | Updates over Wi-Fi at `http://<bridge-ip>/update`, or over USB at `0x10000`. |
| `parts/` | Bootloader, partition table and OTA data. Together with the `_ota.bin` at `0x10000`, flashing these over USB gives the same result as the `_full` image but keeps saved Wi-Fi. |

USB flash addresses: `0x1000` bootloader, `0x8000` partitions, `0xe000` boot_app0, `0x10000` app (`_ota.bin`).
Partition scheme: Minimal SPIFFS (two 1.9 MB app slots for Wi-Fi updates).
