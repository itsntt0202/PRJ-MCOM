# PRJ-MCOM: Shared Task & Fix Board

> **Repository**: `PRJ-MCOM` (Code-only root structure, separated from Google Drive docs)  
> **Runtime**: `C:\ProgramData\radioconda\python.exe` (GNU Radio 3.10.12.0, Python 3.12)  
> **Defense**: Confirmed **Wed 09/12/2026, 13:30** (20-min Presentation + Q&A) | **Code & Report Freeze**: **08/12/2026**  
> **Workflow**: Pull latest `main` -> complete assigned task checkboxes below -> verify locally -> commit & push.

---

## Status Overview

| Task ID | Milestone | Owner | Scope | Current Status |
| :--- | :---: | :--- | :--- | :--- |
| **MCOM-01** | GATE-1 | Van Phuong | Project Registration & Specification | `[PASS]` Completed |
| **MCOM-02** | GATE-2 | Van Phuong | Baseband Audio Framing & Smoke Test (`pcm_framing.py`, `baseband_audio_link.grc`) | `[PASS]` Completed |
| **MCOM-03** | GATE-3 | Quang Thien | Digital Modem Transceiver, FEC & Synchronization (`rf_qpsk_link.grc/.py`) | `[IN PROGRESS]` (~80% — FEC & Cleanup Remaining) |
| **MCOM-04** | GATE-3 | Thuy Tien | Automated Headless BER Sweep Testbed (`ber_sweep.py`, `awgn_ber_qpsk.*`) | `[PASS]` Completed |
| **MCOM-05** | GATE-4 | Van Phuong | Dual-Branch Rayleigh Fading & Custom MRC Block (`mrc_diversity_block.py`, `diversity_rayleigh_link.grc/.py`) | `[PASS]` Completed (Handoff Ready) |
| **MCOM-06** | GATE-4 | Thuy Tien | Multi-Doppler Rayleigh Benchmarking & Diversity Gain (`fading_benchmark.py`) | `[PASS]` Completed (`feat/mcom-06-08`) |
| **MCOM-07** | GATE-5 | Van Phuong | LMS Linear Equalizer, Algorithmic Latency Probe (`<= 5 ms`) & Physics/Doc Reconciliation | `[PASS]` Completed (`feat/mcom-07`) |
| **MCOM-08** | GATE-5 | Thuy Tien & Quang Thien | QT GUI Dashboard (`iem_transceiver_gui.grc`) & Presentation Laptop Audio Test | `[TODO]` Unblocked Now (Build on `iem_transceiver_complete.grc`) |
| **MCOM-09** | GATE-6 | All 3 (Swapped) | Report + Slides (**Van Phuong**) / 20-min Presentation Script + Video Demo (**Thuy Tien & Quang Thien**) | `[TODO]` Script Draft Unblocked Now |
| **MCOM-10** | GATE-6 | All 3 Members | Code Freeze (08/12) & 2x 20-min Full Rehearsals | `[TODO]` Scheduled 08/12 |

---

## Immediate Parallel Handoff (After Pulling MCOM-05)

Teammates do **NOT** need to wait for `MCOM-07` to execute the following work immediately:
- **Thuy Tien (Unblocked Now)**:
  1. Run `MCOM-06` (`fading_benchmark.py`) importing `mrc_combiner` from `mrc_diversity_block.py`.
  2. Run `MCOM-08` hardware soundcard/speaker playback test on the presentation laptop using existing WAV files (`test_audio_48k.wav`, `rx_audio_48k.wav`, `rx_rf_qpsk_48k.wav`, `rx_mrc_rayleigh_48k.wav`).
  3. Co-write `MCOM-09` **20-minute Presentation Script** (Problem Statement, IEM Latency Requirements, AWGN/Doppler Benchmarking, Audio Quality & Demo Walkthrough) and prepare the A/B Video Demo recording plan.
- **Quang Thien (Unblocked Now)**:
  1. Finish `MCOM-03` remaining items below (FEC + `diff_encoder_bb` conflict + cleanup).
  2. Build `MCOM-08` QT GUI Dashboard shell (`iem_transceiver_gui.grc`) on top of `diversity_rayleigh_link.grc` (constellation, FFT, PLR counter, MRC toggle; leave slot for LMS Equalizer).
  3. Co-write `MCOM-09` **20-minute Presentation Script** (Modem Architecture, Timing/Carrier Sync, FEC, Live Demo Operation).
- **Van Phuong (Next)**:
  1. `[PASS]` `MCOM-07` completed on `feat/mcom-07` (`iem_transceiver_complete.grc/.py`, `measure_latency.py`, `constellation_lms_comparison.png/.pdf`, reconciled physics & docs).
  2. Lead `MCOM-09` **IEEE XeLaTeX Report (`report_ieee.tex`)** and **20-minute Defense Slide Deck** (updated ownership: Slides moved from Thuy Tien to Van Phuong).

---

## MCOM-02: Baseband Audio Framing (GATE-2) `[PASS]`

- [x] `pcm_framing.py`: `PCMPacketizerBlock` (48 samples @ 48 kHz -> 104-byte packet with `0xAC62AC62` preamble) & `PCMDepacketizerBlock`.
- [x] `baseband_audio_link.grc` / `.py`: Headless loopback flowgraph.
- [x] `smoke_test_baseband.py`: Verified 100.00% sample recovery, correlation = `1.000000`, SNR = `84.85 dB`, framing delay = `1.000 ms`.

---

## MCOM-03: Digital Modem Transceiver & Synchronization (GATE-3)

### Completed `[PASS]`
- [x] **Deliverable Naming & Compilation**: Created `rf_qpsk_link.grc` and compiled `rf_qpsk_link.py` cleanly via `C:\ProgramData\radioconda\Scripts\grcc.exe` (GNU Radio 3.10.12.0).
- [x] **Core Modem & Sync Blocks**: `digital.constellation_qpsk()`, RRC filters (`sps=4`, `alpha=0.35`, `ntaps=45`), `digital.symbol_sync_cc` (`TED_GARDNER`, `IR_MMSE_8TAP`), `digital.costas_loop_cc` (order 4), and `diff_encoder_bb` / `diff_decoder_bb` (for 90-degree phase ambiguity resolution).
- [x] **GATE-2 Framing Integration (Tx & Rx)**:
  - Removed standalone `multiply_const(127)` / `float_to_char` (8-bit, 16 kHz) path and wired `wavfile_source` (`48000 Hz`) -> `epy_block_packetizer` (104 bytes/packet) -> `packed_to_unpacked_bb(2)` -> QPSK -> `unpacked_to_packed_bb(2)` -> `epy_block_depacketizer` -> `blocks.wavfile_sink` (`48000 Hz`, `FORMAT_PCM_16`).
  - Upgraded `rf_qpsk_link_epy_block_depacketizer.py` with automatic 0..7 bit-shift preamble alignment (`0xAC62AC62`) so no hardcoded `Delay` block is needed.
- [x] **AWGN Baseline & Audio Verification**:
  - Bypassed/separated `selective_fading_model` (GATE-4) and `linear_equalizer` CMA (GATE-5) from the GATE-3 AWGN baseline.
  - Verified `rx_rf_qpsk_48k.wav` (`287,852 bytes`, `48000 Hz`, 16-bit PCM): `99.93%` sample recovery (`143,904 / 144,000`; Packet 0 dropped during sync lock and last packet dropped at EOF). True aligned recovery (`d1[48:]` vs `d2[0:]`) is bit-exact within 1 LSB: correlation = `1.000000`, SNR = `84.85 dB` *(previous `38.97 dB` / `0.999937` reading was a 61-sample 440 Hz periodic alias)*.

### Review of Latest Branch `origin/feat/mcom-03` (`91f9034`, 2026-12-06)
- [x] **Progress Verified on `origin/feat/mcom-03`**:
  - Fixed `samp_rate = 3328000` (`sym_rate = 832000`), re-enabled `fec_generic_decoder_0`, removed `diff_encoder_bb` / `diff_decoder_bb`, and added `blocks_pack_k_bits_bb(k=2)` before `chunks_to_symbols_xx_0` in `QPSK-with-FEC.grc`.
  - Removed unused `variable_0 = 0` from `rf_qpsk_link.grc`.
  - *(Superseded obsolete branch `origin/feat/qpsk-with-fec` / `6ef2ba3`; use `origin/feat/mcom-03` as the official reference branch).*
- [x] **Architecture & Physics Reconciliation** *(Completed in `MCOM-07` on `feat/mcom-07`)*:
  - Unified receiver order (`Rx Dual RRC -> MRC -> Symbol Sync -> T/2 LMS EQ -> Costas`) and locked Single-Source-of-Truth `sym_rate` / `fDTs` / Latency Budget across `WIRELESS_IEM_TRANSCEIVER_MASTER_PLAN.md`, `README.md`, `AGENTS.md`, and `decisions.md` (`ADR-009`).

### Required Fixes to Close `MCOM-03` on `feat/mcom-03` `[TODO]`
- [ ] **1. Consolidate FEC Tx into `rf_qpsk_link.grc` & Delete `QPSK-with-FEC.grc`**:
  - Move the valid Tx FEC blocks from `QPSK-with-FEC.grc` (`cc_enc`, `cc_dec`, `sym_rate = 832000`, `samp_rate = 3328000`, `packed_to_unpacked(bits_per_chunk=1, MSB) -> fec_generic_encoder(cc_enc) -> blocks_pack_k_bits_bb(k=2) -> chunks_to_symbols_bc`) into **`rf_qpsk_link.grc`** (keeping GATE-2 48 kHz 16-bit `epy_block_packetizer`/`depacketizer` and `wavfile_sink`).
  - **Do NOT include `epy_block_0` (Preamble Inserter)**: it inherits `gr.sync_block` with a `256 -> 288` rate mismatch and has no Rx stripper, corrupting the Viterbi trellis. `epy_block_packetizer` already prepends `0xAC62AC62` per 104-byte packet.
  - Delete standalone `QPSK-with-FEC.grc` (legacy `16 kHz` 8-bit / `audio_sink` / hardcoded `E:\...` path / AWGN-before-fading base).
- [ ] **2. Fix FEC Receiver (Rx) Chain for Soft-Decision Viterbi + 90-Degree Phase Ambiguity**:
  - Replace `digital_constellation_decoder_cb_0 -> fec_generic_decoder_0 (byte) -> blocks_unpacked_to_packed_xx_0 (bits_per_chunk=8)` (which feeds `{0..3}` bytes into Viterbi as all-zero soft metrics and fails to pack bits into bytes).
  - Wire Rx as: `digital_costas_loop_cc_0 -> [4-quadrant phase ambiguity resolver] -> digital.constellation_soft_decoder_cf(qpsk_const) -> fec.extended_decoder(cc_dec, threading='none', puncpat='11') -> blocks_unpacked_to_packed_xx(bits_per_chunk=1, MSB) -> epy_block_depacketizer -> blocks_wavfile_sink('rx_rf_qpsk_48k.wav')`.
- [ ] **3. Fix Depacketizer Regression & Final Cleanup in `rf_qpsk_link.grc`**:
  - **Revert regression**: In `rf_qpsk_link.grc` `epy_block_depacketizer`, change `if bit_pos == 0:` back to **`if bit_pos == -1:`** (the `bit_pos == 0` check discards valid byte-aligned packets and breaks preamble search on `-1`).
  - Sync the EOF-safe (`if n_in < 104:`) and `seq_num` jump-guarded depacketizer code from `iem_transceiver_complete_epy_block_depacketizer.py` (`feat/mcom-07`). Note: `<flowgraph>_epy_block_depacketizer.py` files ARE on GitHub (`rf_qpsk_link_epy_block_depacketizer.py`, `iem_transceiver_complete_epy_block_depacketizer.py`) and auto-generated by `grcc.exe` from `.grc`.
  - Remove remaining legacy `bits_per_sample = 8` variable and change `qtgui_time_sink_x_0` `srate` from `samp_rate` to `audio_rate` (`48000`).
  - **Acceptance Check before Push**: Compile cleanly via `grcc.exe rf_qpsk_link.grc`, verify `rx_rf_qpsk_48k.wav` (~`288 KB`, audible recovery, `SNR > 35 dB` aligned), then commit & push to `feat/mcom-03`.
  - *(Note: `digital.symbol_sync_cc` hides the constellation field in GRC when `TED_GARDNER` is selected because Gardner is non-data-aided; no change needed there.)*

---

## MCOM-04: Automated Headless BER Sweep Testbed (GATE-3) `[PASS]`

### Completed `[PASS]`
- [x] **GNU Radio Pipeline Integration**: Upgraded `ber_sweep.py` to execute a headless `gr.top_block` chain (`chunks_to_symbols_bc` -> Tx RRC -> AWGN -> AGC -> Rx RRC -> `symbol_sync_cc(TED_GARDNER)` -> `costas_loop_cc`) via Radioconda Python.
- [x] **Uncoded Theory Validation (`0–8 dB`)**: Empirical Uncoded QPSK matches closed-form $P_b = Q(\sqrt{2 E_b / N_0})$ within **0.048 dB** max margin (target `<= 0.50 dB`).
- [x] **FEC Coding Gain Measurement (`K=7, R=1/2`)**: Added Convolutional FEC (`fec.cc_encoder_make`, `[0o171, 0o133]`) + soft-decision Viterbi decoding (`fec.cc_decoder_make` via `fec.extended_decoder`). Measured **4.77 dB** coding gain at `BER = 1e-4` (`3.57 dB` coded vs `8.33 dB` uncoded; target `>= 2.00 dB`).
- [x] **Extended SNR Sweep & Statistical Depth**: Swept `Eb/N0` from `0` to `12 dB` (1 dB steps, `>= 130k` evaluated bits and `>= 114` errors across active BER points down to `1e-4`).
- [x] **Regenerated Deliverables**: Updated `awgn_ber_qpsk.png` and `awgn_ber_qpsk.pdf` showing `Theory`, `Uncoded QPSK (GNU Radio)`, and `Coded QPSK FEC (K=7, R=1/2, Soft Viterbi)`.

---

## MCOM-05: Dual-Branch Rayleigh Fading & Custom MRC Block (GATE-4) `[PASS]`

### Completed `[PASS]`
- [x] **Custom MRC Python Sync Block (`mrc_diversity_block.py`)**: Implemented `mrc_combiner(gr.sync_block)` with 4 `complex64` inputs `(r1, r2, h1, h2)` and normalized combining `y = (conj(h1)*r1 + conj(h2)*r2) / (|h1|^2 + |h2|^2 + eps)` plus `enable_branch2` toggle for L=1 vs L=2 comparisons.
  - Unit tests verified via `C:\ProgramData\radioconda\python.exe mrc_diversity_block.py`: noiseless recovery `max |y - s| = 2.317e-07` (with zero-gain deep-fade `h1=0` safety), Rayleigh SER @ `sigma=0.25` dropped from `0.05084` (L=1) to `0.00372` (L=2 MRC).
- [x] **Dual-Branch Rayleigh Fading + Shadow CSI Flowgraph (`diversity_rayleigh_link.grc/.py`)**:
  - Compiled cleanly via `C:\ProgramData\radioconda\Scripts\grcc.exe` (`exit=0`).
  - Two independent `channels.fading_model(N=8, fDTs=0.001, LOS=False, K=0.0)` instances (`seed=101`, `seed=202`; verified cross-correlation `0.044`) paired with deterministic twin shadow CSI channels (`1+0j` input, identical seeds, `max diff = 0.0`).
- [x] **End-to-End Audio Recovery Verification (`fDTs=0.001`, `noise_amp=0.15`)**:
  - 1-Branch Rayleigh (`enable_branch2=False`): `8,448 / 144,000` samples (`5.87%`), `lost_pkts = 281`.
  - 2-Branch MRC (`enable_branch2=True`): `143,904 / 144,000` samples (`99.93%`), `lost_pkts = 0`, aligned correlation = `0.999966`, aligned SNR = `41.67 dB` (`rx_mrc_rayleigh_48k.wav`, `287,852 bytes`).
  - *[NOTE]* `diversity_rayleigh_link.py` currently places MRC before Rx RRC (`fading -> add_noise -> mrc -> agc -> rrc_rx`) and sets `fDTs` on `channels.fading_model` running at `samp_rate = 1,664,000`; target architecture alignment (`Rx Dual RRC -> MRC`) will be finalized alongside MCOM-03 FEC integration.

---

## MCOM-06: Multi-Doppler Rayleigh Benchmarking (GATE-4 — Thuy Tien) `[PASS]`

- [x] **Headless Benchmark Script (`fading_benchmark.py`) & Curves (`rayleigh_mrc_doppler_comparison.png/.pdf`)**:
  - **Direct `mrc_combiner` Import & Architecture**: Imported `mrc_combiner` from `mrc_diversity_block.py` inside headless `gr.top_block` pipelines using `Dual Rx RRC (+ 22-tap CSI delay) -> mrc_combiner` across normalized `fDTs` $\in \{10^{-4}, 10^{-3}, 10^{-2}\}$ (labeled strictly by normalized $f_D T_s$, without hardcoded physical velocity labels).
  - **Uncoded QPSK Validation vs Proakis Theory (`BER = 1e-3`, Theory `L=1: 23.97 dB`, `L=2 MRC: 11.09 dB`, `Gain = 12.87 dB`)**:
    - `fDTs = 1e-4`: `L=1 = 24.17 dB`, `L=2 MRC = 10.51 dB`, Diversity Gain = **`13.66 dB`** `[PASS]`.
    - `fDTs = 1e-3`: `L=1 = 23.59 dB`, `L=2 MRC = 10.31 dB`, Diversity Gain = **`13.27 dB`** `[PASS]`.
    - `fDTs = 1e-2`: `L=1 = 23.35 dB`, `L=2 MRC = 10.67 dB`, Diversity Gain = **`12.68 dB`** `[PASS]`.
  - **Coded QPSK FEC (`K=7, R=1/2` Soft Viterbi with Analytical CSI-Weighted LLR, `BER = 1e-3`)**:
    - `fDTs = 1e-4`: `L=1 = 25.98 dB`, `L=2 MRC = 10.75 dB`, Diversity Gain = **`15.24 dB`** `[PASS]`.
    - `fDTs = 1e-3`: `L=1 = 20.25 dB`, `L=2 MRC = 8.98 dB`, Diversity Gain = **`11.27 dB`** `[PASS]`.
    - `fDTs = 1e-2`: `L=1 = 11.72 dB`, `L=2 MRC = 4.50 dB`, Diversity Gain = **`7.22 dB`** `[PASS]`.
  - **Criterion A3 (`>= 3.00 dB` MRC Diversity Gain @ `BER = 1e-3`)**: Verified **`PASS`** across all 6 configurations; saved `rayleigh_mrc_doppler_comparison.png` and `rayleigh_mrc_doppler_comparison.pdf`.

---

## MCOM-07: Multipath Equalization (LMS) & Latency Audit (GATE-5 — Van Phuong) `[PASS]`

### Completed `[PASS]`
- [x] **Complete Multipath + MRC + LMS Flowgraph (`iem_transceiver_complete.grc/.py`)**:
  - Compiled cleanly via `C:\ProgramData\radioconda\Scripts\grcc.exe` (`exit=0`).
  - Unified receiver chain: `Tx RRC -> 2-Ray Multipath ISI (tau=1.5*Ts=6 samples, alpha=0.5*exp(j*pi/4)) -> 2-Branch Rayleigh + AWGN -> Dual Rx RRC (+ 22-sample CSI delay alignment) -> MRC -> AGC (1e-3) -> Symbol Sync (TED_GARDNER, osps=2) -> 15-Tap T/2 Fractionally-Spaced LMS Equalizer (sps=2, mu=0.005) -> Costas Loop -> Demod -> map_bb([0,1,3,2]) -> Diff Decoder -> Depacketizer -> WAV Sink`.
  - Added `digital.map_bb([0, 1, 3, 2])` before/after `chunks_to_symbols`/`constellation_decoder` for full 90-degree Costas phase invariance, and fixed EOF packet handling (`n_in >= 104`) + `seq_num` jump guard in `iem_transceiver_complete_epy_block_depacketizer.py`.
  - Verified full end-to-end audio recovery under Multipath ISI + 2-branch Rayleigh (`fDTs=0.001`, `noise_amp=0.08`): `143,856 / 144,000` samples (`99.90%`), `2,997` packets received, `lost_pkts = 0`, aligned `SNR = 71.15 dB`, `corr = 1.000000` (`rx_iem_complete_48k.wav`, `287,756 bytes`).
- [x] **Multipath ISI Constellation & EVM Verification (`measure_latency.py`, Criterion A4)**:
  - Before LMS EQ: `EVM = 58.99% (-4.58 dB)`, `SER = 0.730402`.
  - After 15-tap $T_s/2$ LMS EQ (`mu = 0.005`): `EVM = 10.17% (-19.85 dB)`, `SER = 0.000000` (**`15.27 dB` EVM reduction**).
  - Saved publication-ready vector/raster plots: `constellation_lms_comparison.png` and `constellation_lms_comparison.pdf`.
- [x] **Empirical Simulation-Domain Algorithmic Latency Audit (`measure_latency.py`, Criterion A5)**:
  - Single-Source-of-Truth physics locked: `832,000 bps` framed (`48 kHz` 16-bit PCM, `104 B/pkt`); Uncoded `416 ksym/s` (`1.664 MSps`, $T_s = 2.4038\ \mu\text{s}$); Coded $R=1/2$ `832 ksym/s` (`3.328 MSps`, $T_s = 1.2019\ \mu\text{s}$).
  - Non-periodic chirp/impulse audio framing probe (`1.0000 ms`) + RF cross-correlation probe (`11 syms` = `0.0264 ms` uncoded / `0.0132 ms` coded) + Soft Viterbi `CC_STREAMING` causal traceback (`30 bits` = `0.0361 ms`).
  - **Measured Total Algorithmic Latency**: **`1.0264 ms`** (Uncoded) and **`1.0493 ms`** (Coded $K=7, R=1/2$) — well below `5.000 ms` KPI (`> 3.95 ms` margin).
- [x] **Repo & Documentation Cleanup**:
  - Updated `AGENTS.md`, `README.md`, `WIRELESS_IEM_TRANSCEIVER_MASTER_PLAN.md`, and `decisions.md` (`ADR-009`; marked `ADR-001` and `ADR-004` as `[SUPERSEDED / DEFERRED]`).

---

## MCOM-08: QT GUI Dashboard & Presentation Audio Test (GATE-5 — Thuy Tien & Quang Thien) `[TODO]`

- [ ] **Hardware Audio Playback Test (Thuy Tien — Unblocked Now)**:
  - Test `audio.sink(48000)` vs `blocks.wavfile_sink` playback on the **exact laptop intended for defense on 09/12** using existing WAV outputs (`test_audio_48k.wav`, `rx_audio_48k.wav`, `rx_rf_qpsk_48k.wav`, `rx_mrc_rayleigh_48k.wav`). Document any `open_waveout_device()` issues and confirm WAV fallback playback.
- [ ] **Real-Time QT GUI Dashboard (`iem_transceiver_gui.grc` — Quang Thien & Thuy Tien)**:
  - Build GUI shell on `diversity_rayleigh_link.grc`: pre/post-processing `qtgui.const_sink_c`, `qtgui.freq_sink_c`, audio `qtgui.time_sink_f` (`audio_rate = 48000`), PLR / `total_lost` indicator, and live bypass checkboxes (`enable_branch2` for MRC now; add LMS bypass once `MCOM-07` lands).

---

## MCOM-09: Final Deliverables (GATE-6 — Updated Ownership Split) `[TODO]`

- [ ] **Deliverable A: IEEE XeLaTeX Technical Report (`report_ieee.tex`) — Van Phuong**:
  - 2-column IEEE format covering architecture, framing, QPSK/FEC, Rayleigh MRC, LMS EQ, reconciled latency budget, and empirical BER/SNR figures (`.pdf` vector plots).
- [ ] **Deliverable B: 20-Minute Defense Slide Deck — Van Phuong** *(reassigned from Thuy Tien)*:
  - AI-accelerated 20-slide deck aligned with the empirical figures (`awgn_ber_qpsk.*`, `rayleigh_mrc_doppler_comparison.*`, constellations, latency budget).
- [ ] **Deliverable C: 20-Minute Presentation Script (Speaker Notes) — Thuy Tien & Quang Thien** *(reassigned from slide authoring — Unblocked Now)*:
  - Draft timed 20-minute speaking script (slide-by-slide cues, transitions, speaker split across all 3 members, and anticipated Q&A talking points).
- [ ] **Deliverable D: Official Video Demo (1080p 60fps MP4) — Thuy Tien (with Quang Thien integration)**:
  - A/B audio & constellation comparison (fading breakdown vs MRC + LMS restoration). Stage A/B MRC script/capture setup now; record final cut after `MCOM-07` + `MCOM-08` merge.

---

## MCOM-10: Code Freeze & Defense Rehearsal (08/12/2026 — All 3 Members) `[TODO]`

- [ ] Total code & report freeze on **08/12/2026**.
- [ ] Verify headless scripts (`smoke_test_baseband.py`, `ber_sweep.py`, `fading_benchmark.py`, `measure_latency.py`) and `grcc.exe` compilation of all `.grc` files.
- [ ] Complete 2 full 20-min dry-run rehearsals with laptop audio/HDMI check prior to **Wed 09/12/2026 at 13:30**.
