# PRJ-MCOM: Ultra-Low Latency Digital Wireless IEM Transceiver

> [!info] Project Context
> - **Course**: `61ECE314` — Mobile Communications (Winter Semester 2026/2027)
> - **Institution**: Vietnamese-German University (VGU)
> - **Instructor**: Dr. Nguyen Tuan Khanh
> - **Team Trio**: Nguyễn Huỳnh Vân Phương, Quang Thiện, Thùy Tiên
> - **Current Progress**: GATE-1..GATE-4 & MCOM-07 Completed, MCOM-09 Slide Deck Built (73% across 10 work packages). Remaining: MCOM-08 (QT GUI + Audio Test), MCOM-09 (Script, Video Demo, Technical Report), MCOM-10 (Freeze, Rehearsal, Defense & Moodle Upload).

---

## 1. Quickstart for Team Members and AI Agents

If you are using an AI coding assistant (DeepSeek, Claude Code, Cursor, Copilot, ChatGPT, Antigravity) to work on this repository:

1. **Read First**: Open [`TASK_BOARD.md`](TASK_BOARD.md) for active assignments, verified metrics, and teammate handoff notes. Detailed specifications live in the Google Drive Management Hub (`AGENT_ONBOARDING_GUIDE.md`, `WIRELESS_IEM_TRANSCEIVER_MASTER_PLAN.md`).
2. **Environment Mandate**: The default terminal `python` on Windows does not contain GNU Radio. **All Python scripts and flowgraphs must run via Radioconda**:
   ```powershell
   & "C:\ProgramData\radioconda\python.exe" <script_name.py>
   ```
3. **Smoke Test Execution**: Verify that the baseband pipeline is working by running:
   ```powershell
   & "C:\ProgramData\radioconda\python.exe" smoke_test_baseband.py
   ```

---

## 2. Repository Structure

```
PRJ-MCOM/
|-- README.md                                 # Project overview & quickstart
|-- TASK_BOARD.md                             # Shared task checklist & handoff notes (MCOM-01..MCOM-10)
|-- AGENTS.md                                 # Workspace topology & runtime directives
|-- generate_test_audio.py                    # Script generating 48 kHz multi-tone test audio
|-- test_audio_48k.wav                        # 3-second reference audio (48 kHz, 16-bit PCM)
|-- pcm_framing.py                            # GATE-2: PCMPacketizerBlock & PCMDepacketizerBlock (104 B/pkt)
|-- baseband_audio_link.grc / .py             # GATE-2: Baseband loopback flowgraph
|-- smoke_test_baseband.py                    # GATE-2: Headless baseband verification script
|-- rf_qpsk_link.grc / .py                    # GATE-3 (MCOM-03): AWGN QPSK + Soft Viterbi FEC + PCM framing
|-- ber_sweep.py                              # GATE-3 (MCOM-04): Headless GNU Radio AWGN BER & Soft Viterbi sweep
|-- awgn_ber_qpsk.png / .pdf                  # GATE-3 (MCOM-04): AWGN BER validation curves
|-- mrc_diversity_block.py                    # GATE-4 (MCOM-05): Custom 2-branch Genie-Aided MRC sync block
|-- diversity_rayleigh_link.grc / .py         # GATE-4 (MCOM-05): Dual-branch Rayleigh + MRC flowgraph
|-- fading_benchmark.py                       # GATE-4 (MCOM-06): Multi-Doppler Rayleigh MRC benchmark
|-- rayleigh_mrc_doppler_comparison.png/.pdf  # GATE-4 (MCOM-06): Multi-Doppler BER & MRC diversity gain curves
|-- iem_transceiver_complete.grc / .py        # GATE-5 (MCOM-07): Complete Multipath ISI + MRC + T/2 LMS EQ transceiver
|-- measure_latency.py                        # GATE-5 (MCOM-07): Empirical algorithmic latency & LMS EVM audit
`-- constellation_lms_comparison.png / .pdf   # GATE-5 (MCOM-07): Pre-EQ vs Post-LMS-EQ QPSK constellation
```

---

## 3. Active Technical Gates

| Milestone | Target Date | Technical Focus | Owners | Status |
| :--- | :---: | :--- | :---: | :---: |
| **GATE-1** | 23/09/2026 | Topic Registration & Approval | Vân Phương | Completed |
| **GATE-2** | 18/11/2026 | Baseband Framing + Headless Smoke Flowgraph ($T_{\text{framing}} = 1.0\text{ ms}$) | Vân Phương | Completed |
| **GATE-3** | 24/11/2026 | QPSK Modem, RRC, Symbol Sync, Costas, Viterbi FEC (`MCOM-03`) + `ber_sweep.py` (`MCOM-04`) | Quang Thiện & Thùy Tiên | Completed |
| **GATE-4** | 30/11/2026 | 2-Branch Rayleigh + MRC Block (`MCOM-05`) + Multi-Doppler Sweeps (`MCOM-06`) | Vân Phương & Thùy Tiên | Completed |
| **GATE-5** | 05/12/2026 | $T_s/2$ LMS Adaptive Equalizer + Latency Audit (`MCOM-07`) + QT GUI & Audio Test (`MCOM-08`) | Vân Phương, Thùy Tiên & Quang Thiện | In Progress (MCOM-07 Done; MCOM-08 Pending) |
| **GATE-6A** | 08/12/2026 | Code & Slide Freeze: 20-min Slides (Vân Phương), Script & Video Demo (Thùy Tiên & Quang Thiện) | All 3 Members | In Progress (Slidev Deck Built; Script & Video Pending) |
| **DEFENSE** | 09/12/2026 13:30 | Confirmed 20-min Presentation + 10-min Q&A (Dr. Khanh & MSc. Nhu) | All 3 Members | Confirmed |
| **GATE-6B** | 17/12/2026 16:00 | Official Moodle Submission: Slides + Technical Report (`conference-template-a4.docx` / `JTE-Template-Eng-01.2026.docx`) | Vân Phương (cùng nhóm) | Upcoming |

---

## 4. Documentation and Markdown Conventions

All documentation files follow strict Obsidian-compatible clean markdown standards:
- Zero icons and emojis.
- Standard Markdown headings (`#`, `##`, `###`).
- Obsidian callout blocks (`> [!info]`, `> [!note]`, `> [!warning]`).
- Strict LaTeX mathematical notation (`$ ... $` and `$$ ... $$`).
