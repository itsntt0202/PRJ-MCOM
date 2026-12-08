# MCOM-08: Presentation Laptop Hardware Audio Playback Report

> [!info] Verification Context
> - **Milestone**: GATE-5 (`MCOM-08` — Hardware Audio Playback Test & Live Demo Readiness)
> - **Owner**: Thuy Tien (tested directly on the defense laptop)
> - **Defense Schedule**: Wed 09/12/2026, 13:30 (`20-min Presentation + 10-min Q&A`)
> - **Verification Script**: [`test_audio_playback.py`](test_audio_playback.py) (`--audit` and `--demo`)

---

## 1. Defense Laptop Runtime & Audio Hardware Environment

- **Python / GNU Radio Runtime**: `D:\radioconda\python.exe` (GNU Radio `3.10.12.0`)
- **Detected Windows Sound Devices (`Win32_SoundDevice`)**:
  - `Realtek High Definition Audio` (`OK`) — Laptop built-in speakers / 3.5 mm jack
  - `NVIDIA High Definition Audio` (`OK`) — HDMI projector / room audio output
  - `NVIDIA Virtual Audio Device (Wave Extensible) (WDM)` (`OK`)
  - `Intel(R) Smart Sound Technology for Bluetooth(R) Audio` (`OK`)
  - `Intel(R) Smart Sound Technology for USB Audio` (`OK`)

---

## 2. `audio.sink(48000)` vs. `blocks.wavfile_sink` Verification Results

Executed via `& "D:\radioconda\python.exe" test_audio_playback.py --audit`:

| WAV File | Channel / Scenario | Duration (s) | Sample Recovery | Aligned SNR | `audio.sink(48000)` | `blocks.wavfile_sink` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `test_audio_48k.wav` | Reference 48 kHz 16-bit PCM (`440 + 880 Hz`) | `3.000` | `100.00%` (`144,000` samples) | `144.53 dB` (ref) | `PASS (0.32s)` | `PASS` |
| `rx_audio_48k.wav` | MCOM-02 Baseband Framing Loopback | `3.000` | `100.00%` (`144,000` samples) | `84.85 dB` | `PASS (0.12s)` | `PASS` |
| `rx_rf_qpsk_48k.wav` | MCOM-03 AWGN QPSK + Soft Viterbi FEC | `2.992` | `99.73%` (`143,616` samples) | `84.86 dB` | `PASS (0.11s)` | `PASS` |
| `rx_mrc_rayleigh_48k.wav` | MCOM-05 2-Branch Rayleigh + MRC (`fDTs=0.001`) | `2.998` | `99.93%` (`143,904` samples) | `41.67 dB` | `PASS (0.11s)` | `PASS` |
| `rx_iem_complete_48k.wav` | MCOM-07 Multipath ISI + 2-Branch MRC + LMS EQ | `2.997` | `99.90%` (`143,856` samples) | `71.15 dB` | `PASS (0.10s)` | `PASS` |
| `rx_rayleigh_1branch_48k.wav` | MCOM-08 Demo: 1-Branch Rayleigh (`enable_branch2=False`) | `3.000` | `6.20%` (`186 / 3000` pkts) | `0.24 dB` | `PASS (0.10s)` | `PASS` |

### Key Findings

1. **Zero `open_waveout_device()` Errors**: Unlike the earlier development machine cited in the Master Plan (`open_waveout_device() failed`), GNU Radio `audio.sink(48000, "", True)` initialized and played cleanly on all **6/6** WAV files (`PASS`) on this defense laptop.
2. **Bit-Exact `blocks.wavfile_sink` Confirmed**: All **6/6** WAV files passed GNU Radio `blocks.wavfile_sink(..., FORMAT_WAV, FORMAT_PCM_16)` round-trip streaming with exact frame counts and `<= 1 LSB` quantization match.
3. **Instant OS Fallback Verified (`winsound`)**: Python's built-in `winsound` (`SND_FILENAME`) is available and integrated into `test_audio_playback.py` (toggleable in one keystroke via `w`) as zero-dependency backup if the lecture hall HDMI/projector audio routing drops mid-demo.
4. **Authentic A/B Breakdown Reference**: `rx_rayleigh_1branch_48k.wav` was generated from the live GNU Radio 1-branch Rayleigh chain (`diversity_rayleigh_link` with `enable_branch2=False`, `fDTs=0.001`, `noise_amp=0.15`), preserving real-time packet timestamps (`186 / 3,000` packets recovered, `2,814` packets lost, `6.20%` recovery) so the live A/B/C playback makes the severe fading dropout unmistakably audible.

---

## 3. Pre-Defense Classroom / HDMI Audio Checklist (09/12/2026, 13:30)

1. Plug in classroom HDMI cable before 13:30, click the Windows taskbar speaker icon, and verify whether audio is routed to **Projector/Room Speakers (`NVIDIA High Definition Audio`)** or **Laptop Speakers (`Realtek High Definition Audio`)**.
2. Run `& "D:\radioconda\python.exe" test_audio_playback.py --demo` in PowerShell and press `1` + `Enter` to confirm room speaker volume is clearly audible without clipping.
3. Keep `w` ready in `--demo` mode: if `audio.sink(48000)` ever stutters over an unfamiliar HDMI driver, pressing `w` switches playback immediately to Windows `winsound`.
