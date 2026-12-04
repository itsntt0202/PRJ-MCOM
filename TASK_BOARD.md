# PRJ-MCOM: Shared Task & Fix Board

> **Repository**: `PRJ-MCOM` (Code-only root structure, separated from Google Drive docs)  
> **Runtime**: `C:\ProgramData\radioconda\python.exe` (GNU Radio 3.10.12.0, Python 3.12)  
> **Workflow**: Pull latest `main` -> complete assigned task checkboxes below -> verify locally -> commit & push.

---

## Status Overview

| Task ID | Milestone | Scope | Current Status |
| :--- | :---: | :--- | :--- |
| **MCOM-01** | GATE-1 | Project Registration & Specification | `[PASS]` Completed |
| **MCOM-02** | GATE-2 | Baseband Audio Framing & Smoke Test (`pcm_framing.py`, `baseband_audio_link.grc`) | `[PASS]` Completed |
| **MCOM-03** | GATE-3 | Digital Modem Transceiver, FEC & Synchronization (`rf_qpsk_link.grc/.py`) | `[IN PROGRESS]` (~80% — FEC Remaining) |
| **MCOM-04** | GATE-3 | Automated Headless BER Sweep Testbed (`ber_sweep.py`, `awgn_ber_qpsk.*`) | `[PASS]` Completed |
| **MCOM-05** | GATE-4 | Dual-Branch Rayleigh Fading & Custom MRC Block (`mrc_diversity_block.py`, `diversity_rayleigh_link.grc/.py`) | `[PASS]` Completed |
| **MCOM-06** | GATE-4 | Multi-Doppler Rayleigh Benchmarking & Diversity Gain (`fading_benchmark.py`) | `[TODO]` Ready for Handoff |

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

### Required Fixes `[TODO]`
- [ ] **Forward Error Correction (FEC) & Differential Coding Conflict**:
  - Add `fec.cc_encoder_make` (Tx) and soft-decision `fec.cc_decoder_make` via `fec.extended_decoder` (Rx) with `K=7`, `rate=2` (`R=1/2`), polynomials `[0o171, 0o133]`.
  - Resolve conflict between hard-decision `diff_encoder_bb(4)` / `diff_decoder_bb(4)` and Soft Viterbi decoding: either remove `diff_encoder_bb`/`diff_decoder_bb` and resolve Costas 90-degree phase ambiguity via preamble/quadrant rotation, or explicitly isolate/document hard-decision trade-offs. Do NOT feed unpacked `{0,1}` FEC bits directly into `diff_encoder_bb(4)` + QPSK `chunks_to_symbols_bc`.
  - Update `sym_rate` to `832000` (`samp_rate = 3328000`, `sps = 4`) to account for the `R=1/2` code rate and re-verify `rx_rf_qpsk_48k.wav` recovery.
  - Clean up / supersede the broken `origin/feat/qpsk-with-fec` draft (`QPSK (with FEC) (1).grc`, which has `samp_rate = 332800` = 0.4 sps and `fec_generic_encoder_0 -> diff_encoder_bb(4)` mismatch).
- [ ] **Depacketizer & Flowgraph Cleanup (`rf_qpsk_link` & `diversity_rayleigh_link`)**:
  - Fix EOF packet drop in `*_epy_block_depacketizer.py` (`if n_in < 105: return 0` drops the final 104-byte packet when `bit_pos == 0`).
  - Guard `seq_num` continuity tracking against single-bit header corruption inflating `total_lost` (or add header CRC).
  - Remove legacy `bits_per_sample = 8` / `variable_0 = 0` variables and fix `qtgui_time_sink_x_0` rate (`audio_rate = 48000`, not `samp_rate`) in `rf_qpsk_link.py`.
- [ ] **Architecture & Physics Reconciliation (Docs + Master Plan)**:
  - Unify receiver block order between code and Master Plan (`Rx Dual RRC -> MRC -> Symbol Sync -> Costas -> LMS EQ`).
  - Reconcile `sym_rate` (`416 ksym/s` uncoded / `832 ksym/s` FEC), `fDTs` physical velocity mapping, and the algorithmic latency budget (`<= 5.0 ms`) across `WIRELESS_IEM_TRANSCEIVER_MASTER_PLAN.md`, `AGENT_ONBOARDING_GUIDE.md`, `AGENTS.md`, and `decisions.md`.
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

## MCOM-06: Multi-Doppler Rayleigh Benchmarking (`[TODO]` — Teammate Handoff Notes)

- [ ] **Headless Benchmark Script (`fading_benchmark.py`) & Curves (`rayleigh_mrc_doppler_comparison.png/.pdf`)**:
  - **Import MRC Block Directly**: Import `mrc_combiner` from `mrc_diversity_block.py` inside a headless `gr.top_block` (similar to `ber_sweep.py`); do not depend on `diversity_rayleigh_link.py` GUI sinks or `rf_qpsk_link.py`.
  - **`fDTs` Boundary Warning**: Sweep normalized `fDTs` values directly (`1e-4`, `1e-3`, `1e-2`) on `channels.fading_model(8, fDTs, False, 0.0, seed)` paired with twin shadow CSI (`1+0j`, identical seeds `101` / `202`). **Do NOT hardcode physical stage velocity `v (m/s)` labels** into plot legends/titles yet — at `samp_rate = 1,664,000` (or symbol-rate `416,000`), `fDTs = 1e-3` does NOT correspond to `v = 1.5 m/s` (`f_D = 12 Hz`); the physical velocity mapping table will be reconciled tonight.
  - **Block Placement for `fading_benchmark.py`**: For symbol-level / matched-filtered MRC benchmarking, prefer `Rx Dual RRC -> MRC` (apply `rrc_rx` per branch before `mrc_combiner`, or run symbol-rate flat fading `s -> h*s + n -> mrc_combiner` as in `mrc_diversity_block.py` unit tests) so MRC combines matched-filtered outputs without pre-RRC noise penalty. Keep Uncoded QPSK vs Coded QPSK (K=7, R=1/2 Soft Viterbi) clearly separated.
