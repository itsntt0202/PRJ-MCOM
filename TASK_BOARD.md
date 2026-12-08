# PRJ-MCOM: Shared Task & Fix Board

> **Repository**: `PRJ-MCOM` (Code-only root structure, separated from Google Drive docs)  
> **Runtime**: `C:\ProgramData\radioconda\python.exe` (GNU Radio 3.10.12.0, Python 3.12)  
> **Defense**: Confirmed **Wed 09/12/2026, 13:30** (`20-min Presentation + 10-min Q&A`, graded by Dr. Khanh & MSc. Nhu) | **Code & Slide Freeze**: **08/12/2026** | **Moodle Submission (Slides + Report)**: **Thu 17/12/2026, 16:00**  
> **Workflow**: Pull latest `main` -> complete assigned task checkboxes below -> verify locally -> commit & push.

---

## Status Overview

| Task ID | Milestone | Owner | Scope | Current Status |
| :--- | :---: | :--- | :--- | :--- |
| **MCOM-01** | GATE-1 | Van Phuong | Project Registration & Specification | `[PASS]` Completed |
| **MCOM-02** | GATE-2 | Van Phuong | Baseband Audio Framing & Smoke Test (`pcm_framing.py`, `baseband_audio_link.grc`) | `[PASS]` Completed |
| **MCOM-03** | GATE-3 | Quang Thien | Digital Modem Transceiver, FEC & Synchronization (`rf_qpsk_link.grc/.py`) | `[PASS]` Completed (Soft Viterbi FEC + PCM framing on `main`, `sym_rate=832 ksym/s`, `samp_rate=3.328 MSps`, `rx_rf_qpsk_48k.wav` verified) |
| **MCOM-04** | GATE-3 | Thuy Tien | Automated Headless BER Sweep Testbed (`ber_sweep.py`, `awgn_ber_qpsk.*`) | `[PASS]` Completed |
| **MCOM-05** | GATE-4 | Van Phuong | Dual-Branch Rayleigh Fading & Custom MRC Block (`mrc_diversity_block.py`, `diversity_rayleigh_link.grc/.py`) | `[PASS]` Completed (Handoff Ready) |
| **MCOM-06** | GATE-4 | Thuy Tien | Multi-Doppler Rayleigh Benchmarking & Diversity Gain (`fading_benchmark.py`) | `[PASS]` Completed (merged on `main`) |
| **MCOM-07** | GATE-5 | Van Phuong | LMS Linear Equalizer, Algorithmic Latency Probe (`<= 5 ms`) & Physics/Doc Reconciliation | `[PASS]` Completed (merged on `main`) |
| **MCOM-08** | GATE-5 | Thuy Tien & Quang Thien | QT GUI Dashboard (`iem_transceiver_gui.grc`) & Presentation Laptop Audio Test | `[PASS]` Completed (`feat/mcom-06-08`) |
| **MCOM-09** | GATE-6 | All 3 (Swapped) | Slides (**08/12**) + Report (**17/12 16:00**, **Van Phuong**) / 20-min Script + Video Demo (**08/12**, **Thuy Tien & Quang Thien**) | `[IN PROGRESS]` (~30% — Slidev 20-slide deck built in `slides/`; Script + Video due 08/12; Technical Report due 17/12 16:00) |
| **MCOM-10** | GATE-6 | All 3 Members | Code & Slide Freeze (**08/12**), 2x 20-min Rehearsals (**09/12 Defense**) & Moodle Upload (**17/12 16:00**) | `[TODO]` Scheduled (08/12 Freeze / 09/12 Defense / 17/12 16:00 Moodle) |

---

## Immediate Parallel Handoff (After Pulling MCOM-05)

Teammates do **NOT** need to wait for `MCOM-07` to execute the following work immediately:
- **Thuy Tien (Unblocked Now)**:
  1. `[PASS]` `MCOM-06` (`fading_benchmark.py`) completed and merged into `main`.
  2. `[PASS]` `MCOM-08` hardware soundcard/speaker playback test verified on defense laptop (`test_audio_playback.py`, `MCOM08_AUDIO_TEST_REPORT.md`, `rx_rayleigh_1branch_48k.wav` — `6/6` `audio.sink(48000)` & `wavfile_sink` PASS).
  3. Co-write `MCOM-09` **20-minute Presentation Script** (Problem Statement, IEM Latency Requirements, AWGN/Doppler Benchmarking, Audio Quality & Demo Walkthrough) and record the A/B Video Demo (`08/12` Freeze).
- **Quang Thien (Unblocked Now)**:
  1. `[PASS]` `MCOM-03` Soft Viterbi FEC + PCM framing consolidated and verified on `main`.
  2. Build `MCOM-08` QT GUI Dashboard (`iem_transceiver_gui.grc`) directly on `iem_transceiver_complete.grc` (constellation, FFT, audio scope, PLR counter, live `enable_branch2` MRC & LMS bypass toggles).
  3. Co-write `MCOM-09` **20-minute Presentation Script** (Modem Architecture, Timing/Carrier Sync, FEC, Live Demo Operation; `08/12` Freeze).
- **Van Phuong**:
  1. `[PASS]` `MCOM-07` completed and merged on `main` (`iem_transceiver_complete.grc/.py`, `measure_latency.py`, `constellation_lms_comparison.png/.pdf`, reconciled physics & docs).
  2. `[IN PROGRESS]` `MCOM-09` **20-minute Defense Slide Deck** (`slides/`, Slidev 20-slide deck built — review & export backup PDF before `08/12` Freeze) and **Technical Report** (`conference-template-a4.docx` [Primary] / `JTE-Template-Eng-01.2026.docx` [Alternative], `10/12 - 17/12 16:00` Moodle due).

---

## MCOM-02: Baseband Audio Framing (GATE-2) `[PASS]`

- [x] `pcm_framing.py`: `PCMPacketizerBlock` (48 samples @ 48 kHz -> 104-byte packet with `0xAC62AC62` preamble) & `PCMDepacketizerBlock`.
- [x] `baseband_audio_link.grc` / `.py`: Headless loopback flowgraph.
- [x] `smoke_test_baseband.py`: Verified 100.00% sample recovery, correlation = `1.000000`, SNR = `84.85 dB`, framing delay = `1.000 ms`.

---

## MCOM-03: Digital Modem Transceiver & Synchronization (GATE-3) `[PASS]`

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

### Required Fixes to Close `MCOM-03` `[PASS]`
- [x] **1. Consolidate FEC Tx into `rf_qpsk_link.grc` & Exclude `QPSK-with-FEC.grc`**:
  - Integrated `cc_enc`, `cc_dec`, `sym_rate = 832000`, `samp_rate = 3328000`, `packed_to_unpacked(bits_per_chunk=1, MSB) -> fec_extended_encoder(cc_enc) -> pack_k_bits(k=2) -> chunks_to_symbols_bc` into **`rf_qpsk_link.grc`** (keeping GATE-2 48 kHz 16-bit `epy_block_packetizer`/`depacketizer` and `wavfile_sink`, without legacy `epy_block_0`).
  - `QPSK-with-FEC.grc` is excluded from `main`.
- [x] **2. Fix FEC Receiver (Rx) Chain for Soft-Decision Viterbi**:
  - Wired Rx as: `digital_costas_loop_cc_0 -> digital.constellation_soft_decoder_cf(qpsk_const, -1) -> fec.extended_decoder(cc_dec, threading=None, puncpat='11') -> blocks.pack_k_bits_bb(8) -> epy_block_depacketizer -> blocks.wavfile_sink('rx_rf_qpsk_48k.wav')`.
- [x] **3. Fix Depacketizer Regression & Final Cleanup in `rf_qpsk_link.grc`**:
  - Restored `if bit_pos == -1:` and synced EOF-safe (`if n_in < 104:`) + `seq_num` jump guard in `epy_block_depacketizer`.
  - Removed unused `bits_per_sample = 8` and `variable_0 = 0`, set `sym_rate = 832000`, `samp_rate = 3328000` (`ADR-009`), and kept `qtgui_time_sink_x_0` rate at `audio_rate` (`48000`).
  - **Acceptance Check Verified**: Compiled cleanly via `grcc.exe rf_qpsk_link.grc` (`exit=0`) and executed headlessly (`rx_rf_qpsk_48k.wav`: `143,616 / 144,000` samples = `99.73%`, `corr = 1.000000`, aligned `SNR = 84.86 dB`).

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

## MCOM-08: QT GUI Dashboard & Presentation Audio Test (GATE-5 — Thuy Tien & Quang Thien) `[PASS]`

- [x] **Hardware Audio Playback Test (Thuy Tien — Verified on Defense Laptop)**:
  - Audited `audio.sink(48000)` vs `blocks.wavfile_sink` + Windows `winsound` fallback via `test_audio_playback.py --audit` across all 5 repo WAVs (`test_audio_48k.wav`, `rx_audio_48k.wav`, `rx_rf_qpsk_48k.wav`, `rx_mrc_rayleigh_48k.wav`, `rx_iem_complete_48k.wav`) plus generated 1-branch Rayleigh breakdown clip `rx_rayleigh_1branch_48k.wav` (`186/3000` pkts = `6.20%` recovery, `2814` lost).
  - Verified **`6/6` `PASS` on GNU Radio `audio.sink(48000)`** (zero `open_waveout_device()` errors on `Realtek High Definition Audio` / `NVIDIA High Definition Audio`), **`6/6` `PASS` on `blocks.wavfile_sink`**, and interactive `--demo` console (`1-5`, `a` auto A/B/C, `g` QT GUI launcher, `w` `winsound` toggle). Full findings documented in `MCOM08_AUDIO_TEST_REPORT.md`.
- [x] **Real-Time QT GUI Dashboard (`iem_transceiver_gui.grc/.py` — Built on `iem_transceiver_complete.grc`)**:
  - Compiled cleanly via `grcc.exe` (`exit=0`) in a 0-overlap 4-stage GRC layout (`virtual_sink`/`virtual_source`: `tx_rf`, `mrc_out`, `rx_syms`) with continuous `repeat=True` + `blocks_throttle2(48000)` real-time pacing, combined Tx/Post-MRC `qtgui_freq_sink_x`, Pre-EQ & Active Rx `qtgui_const_sink_x`, `qtgui_time_sink_x` (`48000 Hz`), `noise_amp` & `isi_gain` sliders, live `enable_branch2` MRC & `enable_lms` bypass checkboxes, 200-pkt sliding-window `qtgui_number_sink` PLR gauge, and real-time **Instantaneous Post-MRC SNR (dB)** gauge (`qtgui_number_sink_snr`).
  - Hardened live toggle recovery with MMSE-regularized MRC (`reg = max(0.05, 0.25*noise_amp^2)`, `clip_mag = 3.0`), `LMS -> Costas -> Selector` placement (preventing Costas frequency rail on `LMS=OFF`), and `snippet_costas_bounds` (`[-0.05, +0.05] rad/sym`).
  - Verified all 7 live PyQt5 transitions (`Init` -> `LMS=OFF` (`100%`) -> `LMS=ON` (`0.00%`) -> `MRC=OFF` -> `MRC=ON` (`0.00%`) -> `MRC=OFF + noise=0.30` -> `Recovery` (`0.00%` PLR)).

---

## MCOM-09: Final Deliverables (GATE-6 — Updated Ownership Split & Moodle Templates) `[IN PROGRESS]`

- [ ] **Deliverable A: Official Technical Report (`10/12 – 17/12/2026 16:00` Moodle Due) — Van Phuong**:
  - Format per official Moodle templates archived in Management Hub `Mobile Communication Project/Templates/`:
    - **Primary (`conference-template-a4.docx`)**: IEEE Conference A4 2-column format (`595.30 x 841.90 pt`, `18 pt` gutter, Roman-numeral Heading 1, no subtitles/math/symbols in Title/Abstract, `Fig. 1` captions below, flush-right `(1)` equations, `[1]` IEEE citations).
    - **Alternative (`JTE-Template-Eng-01.2026.docx`)**: JTE A4 1-column IMRAD (`<= 10` pages excluding References & Authors' Biography, 150-250 word structured abstract, >=5 keywords, mandatory Conflict of Interest, Declaration of Generative AI, Data Availability Statement, and ORCID biographies).
  - Covers architecture, framing, QPSK/FEC, Rayleigh MRC, $T_s/2$ LMS EQ, reconciled latency budget (`1.0264 ms` / `1.0493 ms`), empirical BER/SNR figures (`.pdf` vector plots), and post-defense Q&A refinements.
- [~] **Deliverable B: 20-Minute Defense Slide Deck (`08/12` Freeze; also uploaded to Moodle by `17/12 16:00`) — Van Phuong** *(reassigned from Thuy Tien)*:
  - Slidev 20-slide Emerald Editorial deck scaffolded and built in `slides/` (`slides.md` -> `dist/index.html`) using verified empirical figures (`awgn_ber_qpsk.*`, `rayleigh_mrc_doppler_comparison.*`, `constellation_lms_comparison.*`, latency budget). Remaining: final review & backup PDF export before `08/12` Freeze.
- [ ] **Deliverable C: 20-Minute Presentation Script (Speaker Notes, `08/12` Freeze) — Thuy Tien & Quang Thien** *(reassigned from slide authoring — Unblocked Now)*:
  - Draft timed 20-minute speaking script (slide-by-slide cues, transitions, speaker split across all 3 members, and anticipated 10-min Q&A talking points).
- [ ] **Deliverable D: Official Video Demo (1080p 60fps MP4, `08/12` Freeze) — Thuy Tien (with Quang Thien integration)**:
  - A/B audio & constellation comparison (fading breakdown vs MRC + LMS restoration). Stage A/B capture now; record final cut after `MCOM-08` QT GUI integration.

---

## MCOM-10: Code/Slide Freeze, Defense Rehearsal & Moodle Submission `[TODO]`

- [ ] Total code, slide deck, script & video demo freeze on **08/12/2026**.
- [ ] Verify headless scripts (`smoke_test_baseband.py`, `ber_sweep.py`, `fading_benchmark.py`, `measure_latency.py`) and `grcc.exe` compilation of all `.grc` files.
- [ ] Complete 2 full 20-min dry-run rehearsals (+ 10-min Q&A prep) with laptop audio/HDMI check prior to **Wed 09/12/2026 at 13:30** (`Dr. Khanh & MSc. Nhu`).
- [ ] Polish Technical Report post-defense (`10/12 – 17/12`) and upload both **Slides + Report** to Moodle `Final Project Submission` before **Thu 17/12/2026 at 16:00**.
