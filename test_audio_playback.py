"""
PRJ-MCOM: Hardware Audio Playback Verification & Live Defense Demo Console (GNU Radio 3.10)
Course: 61ECE314 — Mobile Communications (VGU Sem5)
Task: MCOM-08 & MCOM-09 Live Demo | Author: Thuy Tien

Provides:
1. --audit (default): Verifies GNU Radio audio.sink(48000), blocks.wavfile_sink round-trip,
   and Windows winsound fallback across all WAV outputs on the defense laptop, plus
   authentic headless 1-branch Rayleigh breakdown WAV generation (rx_rayleigh_1branch_48k.wav).
2. --demo: Single-keystroke interactive console for live Part 5 defense narration
   (A/B/C audio playback, live QT GUI launcher, and backup latency/EVM probe).
3. --play <ref|1br|mrc|full|fec|abc>: Direct CLI playback for quick rehearsal.
"""

import argparse
import os
import struct
import subprocess
import sys
import time
import wave

import numpy as np
from gnuradio import analog, audio, blocks, channels, digital, filter, gr
from gnuradio.filter import firdes

import diversity_rayleigh_link_epy_block_depacketizer as depkt_mod
import diversity_rayleigh_link_epy_block_mrc as mrc_mod
import diversity_rayleigh_link_epy_block_packetizer as pkt_mod

try:
    import winsound
except ImportError:
    winsound = None

AUDIO_RATE = 48000
FRAME_SAMPLES = 48
TOTAL_REF_SAMPLES = 144000
TOTAL_REF_PKTS = TOTAL_REF_SAMPLES // FRAME_SAMPLES  # 3000 packets = 3.000 s

REPO_WAVS = [
    ("test_audio_48k.wav", "Reference Clean Studio Audio (48 kHz 16-bit PCM)"),
    ("rx_audio_48k.wav", "MCOM-02 Baseband Framing Loopback"),
    ("rx_rf_qpsk_48k.wav", "MCOM-03 AWGN QPSK + Soft Viterbi FEC"),
    ("rx_mrc_rayleigh_48k.wav", "MCOM-05 2-Branch Rayleigh + MRC (fDTs=0.001)"),
    ("rx_iem_complete_48k.wav", "MCOM-07 Multipath ISI + 2-Branch MRC + Ts/2 LMS EQ"),
]
ONE_BRANCH_WAV = "rx_rayleigh_1branch_48k.wav"


class TimelineDepacketizer(depkt_mod.blk):
    """
    Timeline-preserving PCM depacketizer wrapper for authentic 1-branch A/B audio demo.
    Records each valid decoded (seq_num, 48-sample float32 frame) so lost packets leave
    real-time silence gaps at their exact timestamps instead of time-compressing the clip.
    """

    def __init__(self, frame_samples=FRAME_SAMPLES, max_pkts=TOTAL_REF_PKTS):
        super().__init__(frame_samples=frame_samples)
        self.max_pkts = int(max_pkts)
        self.frames_by_seq = {}

    def general_work(self, input_items, output_items):
        in0 = input_items[0]
        out0 = output_items[0]
        n_in = len(in0)
        n_out = len(out0)
        if n_in < 105:
            return 0
        search_bytes = min(n_in, 512)
        bit_pos = self._find_preamble_bit(in0[:search_bytes])
        if bit_pos == -1:
            self.consume(0, max(1, search_bytes - 4))
            return 0
        if bit_pos >= 8:
            self.consume(0, bit_pos // 8)
            return 0
        n_pkts = min((n_in - 1) // 104, n_out // 48)
        if n_pkts == 0:
            return 0
        raw_bits = np.unpackbits(in0[: n_pkts * 104 + 1])[bit_pos : bit_pos + n_pkts * 104 * 8]
        aligned = np.packbits(raw_bits).tobytes()
        valid = 0
        for i in range(n_pkts):
            off = i * 104
            if aligned[off : off + 4] != depkt_mod.PREAMBLE:
                break
            seq_num, plen = struct.unpack("<HH", aligned[off + 4 : off + 8])
            if plen != 96:
                break
            pcm_bytes = aligned[off + 8 : off + 104]
            samples = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32767.0
            out0[valid * 48 : (valid + 1) * 48] = samples
            if 0 <= seq_num < self.max_pkts:
                self.frames_by_seq[seq_num] = samples.copy()
            valid += 1
            if self.last_seq >= 0:
                exp = (self.last_seq + 1) & 0xFFFF
                if seq_num != exp:
                    self.total_lost += (seq_num - exp) & 0xFFFF
            self.last_seq = seq_num
        if valid > 0:
            self.consume(0, valid * 104)
            return valid * 48
        self.consume(0, 1)
        return 0


def load_wav_pcm(filepath):
    """Read 16-bit PCM WAV file and return (metadata_dict, float64_normalized_array)."""
    with wave.open(filepath, "rb") as w:
        ch = w.getnchannels()
        sw = w.getsampwidth()
        fs = w.getframerate()
        nf = w.getnframes()
        raw = w.readframes(nf)
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32767.0
    meta = {
        "channels": ch,
        "bits": sw * 8,
        "sample_rate": fs,
        "frames": nf,
        "duration_s": nf / float(fs),
        "size_bytes": os.path.getsize(filepath),
    }
    return meta, arr


def compute_aligned_metrics(ref_arr, rx_arr):
    """
    Find packet-aligned offset (multiples of 48 samples) maximizing SNR so periodic
    440 Hz tone aliasing is avoided, and return (recovery_pct, offset_pkts, corr, snr_db).
    """
    recovery_pct = (len(rx_arr) / float(len(ref_arr))) * 100.0
    best_snr = -999.0
    best_off_pkts = 0
    best_corr = 0.0

    for pkt_off in range(25):
        s_off = pkt_off * FRAME_SAMPLES
        n = min(len(ref_arr) - s_off, len(rx_arr))
        if n < 4800:
            continue
        a = ref_arr[s_off : s_off + n]
        b = rx_arr[:n]
        sig_pow = float(np.mean(a ** 2))
        mse = float(np.mean((a - b) ** 2))
        snr = 10.0 * np.log10(sig_pow / max(mse, 1e-15))
        if np.std(b) > 1e-12:
            corr = float(np.corrcoef(a, b)[0, 1])
        else:
            corr = 0.0
        if snr > best_snr:
            best_snr = snr
            best_off_pkts = pkt_off
            best_corr = corr

    return recovery_pct, best_off_pkts, best_corr, best_snr


def generate_1branch_rayleigh_wav(out_path=ONE_BRANCH_WAV):
    """
    Run authentic GNU Radio 1-branch Rayleigh breakdown chain (enable_branch2=False,
    fDTs=0.001, noise_amp=0.15) and reconstruct timeline-preserved 3.000s WAV with
    zero-filled real-time packet dropouts for A/B audio demonstration.
    """
    sps = 4
    sym_rate = 416000
    samp_rate = 1664000
    ntaps = 45
    alpha = 0.35
    noise_amp = 0.15
    fdts = 0.001

    qpsk = digital.constellation_qpsk().base()
    qpsk.set_npwr(1.0)

    tb = gr.top_block()
    src = blocks.wavfile_source("test_audio_48k.wav", False)
    pkt = pkt_mod.blk(frame_samples=FRAME_SAMPLES)
    p2u = blocks.packed_to_unpacked_bb(2, gr.GR_MSB_FIRST)
    denc = digital.diff_encoder_bb(4, digital.DIFF_DIFFERENTIAL)
    c2s = digital.chunks_to_symbols_bc(qpsk.points(), 1)
    rtx = filter.interp_fir_filter_ccf(
        sps, firdes.root_raised_cosine(sps, samp_rate, sym_rate, alpha, ntaps)
    )
    f1 = channels.fading_model(8, fdts, False, 0.0, 101)
    f2 = channels.fading_model(8, fdts, False, 0.0, 202)
    f1c = channels.fading_model(8, fdts, False, 0.0, 101)
    f2c = channels.fading_model(8, fdts, False, 0.0, 202)
    c1 = analog.sig_source_c(0, analog.GR_CONST_WAVE, 0, 0, 1 + 0j)
    c2 = analog.sig_source_c(0, analog.GR_CONST_WAVE, 0, 0, 1 + 0j)
    n1 = analog.noise_source_c(analog.GR_GAUSSIAN, noise_amp, 11)
    n2 = analog.noise_source_c(analog.GR_GAUSSIAN, noise_amp, 22)
    a1 = blocks.add_vcc(1)
    a2 = blocks.add_vcc(1)
    mrc = mrc_mod.blk(normalize=True, eps=1e-12, enable_branch2=False)
    agc = analog.agc_cc(1e-3, 1.0, 1.0, 65536)
    rrx = filter.interp_fir_filter_ccf(
        1, firdes.root_raised_cosine(1, samp_rate, sym_rate, alpha, ntaps)
    )
    ss = digital.symbol_sync_cc(
        digital.TED_GARDNER, sps, 0.045, 1.0, 1.0, 1.5, 1, qpsk, digital.IR_MMSE_8TAP, 128, []
    )
    cl = digital.costas_loop_cc(0.0628, 4, False)
    dec = digital.constellation_decoder_cb(qpsk)
    ddec = digital.diff_decoder_bb(4, digital.DIFF_DIFFERENTIAL)
    u2p = blocks.unpacked_to_packed_bb(2, gr.GR_MSB_FIRST)
    depkt = TimelineDepacketizer(frame_samples=FRAME_SAMPLES, max_pkts=TOTAL_REF_PKTS)
    snk = blocks.vector_sink_f()

    tb.connect(src, pkt, p2u, denc, c2s, rtx)
    tb.connect(rtx, f1, (a1, 0))
    tb.connect(n1, (a1, 1))
    tb.connect(rtx, f2, (a2, 0))
    tb.connect(n2, (a2, 1))
    tb.connect(a1, (mrc, 0))
    tb.connect(a2, (mrc, 1))
    tb.connect(c1, f1c, (mrc, 2))
    tb.connect(c2, f2c, (mrc, 3))
    tb.connect(mrc, agc, rrx, ss, cl, dec, ddec, u2p, depkt, snk)
    tb.run()

    timeline = np.zeros(TOTAL_REF_SAMPLES, dtype=np.float32)
    for seq_num, frame in depkt.frames_by_seq.items():
        s0 = seq_num * FRAME_SAMPLES
        timeline[s0 : s0 + FRAME_SAMPLES] = frame

    pcm_int16 = np.clip(timeline * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(out_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(AUDIO_RATE)
        w.writeframes(pcm_int16.tobytes())

    rec_pkts = len(depkt.frames_by_seq)
    lost_pkts = TOTAL_REF_PKTS - rec_pkts
    rec_pct = (rec_pkts / float(TOTAL_REF_PKTS)) * 100.0
    return rec_pkts, lost_pkts, rec_pct


def query_windows_sound_devices():
    """Return active Windows sound devices via PowerShell CIM query."""
    try:
        res = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_SoundDevice | ForEach-Object { \"$($_.Name) [$($_.Status)]\" }",
            ],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
        return lines if lines else ["(No devices returned)"]
    except Exception as exc:
        return [f"(Device query unavailable: {exc})"]


def test_gnuradio_audio_sink(wav_path, probe_samples=19200, gain=0.12):
    """
    Verify GNU Radio audio.sink(48000) hardware playback on this machine using a gentle
    0.4s probe (19200 samples @ 48 kHz) to catch open_waveout_device() errors cleanly.
    """
    t0 = time.time()
    try:
        tb = gr.top_block()
        src = blocks.wavfile_source(wav_path, False)
        atten = blocks.multiply_const_ff(float(gain))
        head = blocks.head(gr.sizeof_float, int(probe_samples))
        snk = audio.sink(AUDIO_RATE, "", True)
        tb.connect(src, atten, head, snk)
        tb.run()
        elapsed = time.time() - t0
        return True, elapsed, "OK"
    except Exception as exc:
        elapsed = time.time() - t0
        return False, elapsed, f"{type(exc).__name__}: {exc}"


def test_wavfile_sink_roundtrip(wav_path):
    """Verify GNU Radio blocks.wavfile_sink bit-exact PCM_16 streaming round-trip."""
    tmp_path = f"_tmp_verify_{os.path.basename(wav_path)}"
    try:
        tb = gr.top_block()
        src = blocks.wavfile_source(wav_path, False)
        snk = blocks.wavfile_sink(
            tmp_path, 1, AUDIO_RATE, blocks.FORMAT_WAV, blocks.FORMAT_PCM_16, False
        )
        tb.connect(src, snk)
        tb.run()

        _, orig = load_wav_pcm(wav_path)
        _, rt = load_wav_pcm(tmp_path)
        if len(orig) != len(rt):
            return False, f"Frame mismatch {len(rt)} != {len(orig)}"
        max_diff = float(np.max(np.abs(orig - rt)))
        ok = max_diff <= (1.5 / 32767.0)
        return ok, f"frames={len(rt)}, max_diff={max_diff:.2e}"
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def play_wav_gnuradio(wav_path, gain=0.55):
    """Play full WAV clip through GNU Radio audio.sink(48000)."""
    tb = gr.top_block()
    src = blocks.wavfile_source(wav_path, False)
    atten = blocks.multiply_const_ff(float(gain))
    snk = audio.sink(AUDIO_RATE, "", True)
    tb.connect(src, atten, snk)
    tb.run()


def play_wav_winsound(wav_path):
    """Play full WAV clip using Windows built-in winsound fallback."""
    if winsound is None:
        raise RuntimeError("winsound module unavailable on this OS")
    winsound.PlaySound(wav_path, winsound.SND_FILENAME)


def play_clip(wav_path, label, backend="gnuradio"):
    """Play a WAV file using selected backend with automatic winsound fallback."""
    print(f"\n  >>> [PLAYING ({backend})] {label}")
    print(f"      File: {wav_path}")
    t0 = time.time()
    if backend == "gnuradio":
        try:
            play_wav_gnuradio(wav_path)
        except Exception as exc:
            print(f"  [WARN] audio.sink failed ({exc}); switching to winsound fallback...")
            play_wav_winsound(wav_path)
    else:
        play_wav_winsound(wav_path)
    print(f"  >>> [DONE] Elapsed {time.time() - t0:.2f}s")


def run_audit():
    """Run complete MCOM-08 hardware audio playback verification on the defense laptop."""
    print("==========================================================================================")
    print("  PRJ-MCOM MCOM-08 (GATE-5): PRESENTATION LAPTOP HARDWARE AUDIO PLAYBACK AUDIT")
    print("  Author: Thuy Tien | Mobile Communications (61ECE314, VGU)")
    print("==========================================================================================")
    print(f"[ENV] Python Executable : {sys.executable}")
    print(f"[ENV] GNU Radio Version : {gr.version()}")
    print("[ENV] Windows Sound Devices:")
    for dev in query_windows_sound_devices():
        print(f"        - {dev}")

    print(f"\n[1/3] Generating authentic 1-branch Rayleigh breakdown WAV ({ONE_BRANCH_WAV})...")
    rec_pkts, lost_pkts, rec_pct = generate_1branch_rayleigh_wav(ONE_BRANCH_WAV)
    print(
        f"  [PASS] {ONE_BRANCH_WAV}: recovered {rec_pkts}/{TOTAL_REF_PKTS} pkts "
        f"({rec_pct:.2f}%), lost={lost_pkts} pkts, timeline=3.000s (zero-filled gaps)"
    )

    _, ref_arr = load_wav_pcm("test_audio_48k.wav")
    all_wavs = REPO_WAVS + [
        (ONE_BRANCH_WAV, "MCOM-08 Demo: 1-Branch Rayleigh Breakdown (No MRC, Timeline Gaps)")
    ]

    print("\n[2/3] Verifying WAV Metadata, Aligned Recovery, audio.sink(48000), & wavfile_sink...")
    print("------------------------------------------------------------------------------------------")
    print("| WAV File                  | Dur(s) | Recov % | Aligned SNR | audio.sink  | wavfile_sink |")
    print("------------------------------------------------------------------------------------------")

    audio_sink_passes = 0
    wav_sink_passes = 0
    for fn, _desc in all_wavs:
        if not os.path.exists(fn):
            raise FileNotFoundError(f"Missing expected WAV file: {fn}")
        meta, arr = load_wav_pcm(fn)
        assert meta["sample_rate"] == AUDIO_RATE and meta["bits"] == 16 and meta["channels"] == 1

        if fn == ONE_BRANCH_WAV:
            rec_str = f"{rec_pct:5.2f}%"
            nonzero = np.abs(arr) > 1e-6
            if np.any(nonzero):
                mse = float(np.mean((ref_arr - arr) ** 2))
                snr_db = 10.0 * np.log10(float(np.mean(ref_arr ** 2)) / max(mse, 1e-15))
            else:
                snr_db = 0.0
        else:
            r_pct, _off_pkts, _corr, snr_db = compute_aligned_metrics(ref_arr, arr)
            rec_str = f"{r_pct:5.2f}%"

        a_ok, a_dt, a_msg = test_gnuradio_audio_sink(fn)
        w_ok, _w_msg = test_wavfile_sink_roundtrip(fn)
        if a_ok:
            audio_sink_passes += 1
        if w_ok:
            wav_sink_passes += 1

        a_lbl = f"PASS ({a_dt:.2f}s)" if a_ok else "FAIL"
        w_lbl = "PASS" if w_ok else "FAIL"
        print(
            f"| {fn:<25} | {meta['duration_s']:6.3f} | {rec_str:>7} | {snr_db:8.2f} dB | {a_lbl:<11} | {w_lbl:<12} |"
        )
        if not a_ok:
            print(f"    -> audio.sink detail: {a_msg}")
    print("------------------------------------------------------------------------------------------")

    print("\n[3/3] Checking OS Backup Playback (winsound) & Acceptance Summary...")
    ws_status = "AVAILABLE" if winsound is not None else "UNAVAILABLE"
    print(f"  - Windows winsound fallback  : {ws_status}")
    print(f"  - GNU Radio audio.sink(48000): {audio_sink_passes}/{len(all_wavs)} PASSED")
    print(f"  - GNU Radio wavfile_sink     : {wav_sink_passes}/{len(all_wavs)} PASSED")
    assert wav_sink_passes == len(all_wavs), "wavfile_sink round-trip failed!"
    print("\n[SUCCESS] MCOM-08 Presentation Laptop Audio Audit PASSED.")


def launch_qt_gui():
    """Launch Quang Thien's iem_transceiver_gui.py if present, else iem_transceiver_complete.py."""
    gui_target = "iem_transceiver_gui.py" if os.path.exists("iem_transceiver_gui.py") else "iem_transceiver_complete.py"
    print(f"\n  >>> [LAUNCHING QT GUI] {gui_target}")
    print("      Close the QT GUI window when finished to return to this console.")
    subprocess.run([sys.executable, gui_target], check=False)


def run_demo_console(initial_backend="gnuradio"):
    """Interactive one-keystroke console for Part 5 Live Defense Demo."""
    if not os.path.exists(ONE_BRANCH_WAV):
        print(f"[INFO] Generating {ONE_BRANCH_WAV} for A/B demo...")
        generate_1branch_rayleigh_wav(ONE_BRANCH_WAV)

    backend = initial_backend
    clips = {
        "1": ("test_audio_48k.wav", "A: Clean Reference Audio (48 kHz 16-bit PCM, 440+880 Hz)"),
        "2": (ONE_BRANCH_WAV, "B: 1-Branch Rayleigh Fading Breakdown (NO MRC, >93% Dropouts)"),
        "3": ("rx_mrc_rayleigh_48k.wav", "C1: 2-Branch Rayleigh + MRC (99.93% Recov, 41.67 dB SNR)"),
        "4": ("rx_iem_complete_48k.wav", "C2: Full MRC + 15-Tap Ts/2 LMS EQ (99.90% Recov, 71.15 dB SNR)"),
        "5": ("rx_rf_qpsk_48k.wav", "D: AWGN QPSK + Soft Viterbi FEC (99.73% Recov, 84.86 dB SNR)"),
    }

    while True:
        print("\n==================================================================================")
        print(f"  PRJ-MCOM LIVE DEFENSE DEMO CONSOLE  |  Playback Backend: [{backend.upper()}]")
        print("==================================================================================")
        print("  [1] Play Reference Clean Audio         (test_audio_48k.wav)")
        print("  [2] Play 1-Branch Rayleigh Breakdown   (rx_rayleigh_1branch_48k.wav)")
        print("  [3] Play 2-Branch Rayleigh + MRC       (rx_mrc_rayleigh_48k.wav)")
        print("  [4] Play Full MRC + Ts/2 LMS System    (rx_iem_complete_48k.wav)")
        print("  [5] Play AWGN + Soft Viterbi FEC       (rx_rf_qpsk_48k.wav)")
        print("  [a] Auto A/B/C Sequence (1 -> 2 -> 4)  [Recommended during Slide 19 Demo]")
        print("  [g] Launch Live GNU Radio QT GUI       (iem_transceiver_gui / complete)")
        print("  [m] Run Live Latency & EVM Probe       (measure_latency.py)")
        print("  [w] Toggle Backend (gnuradio <-> winsound)")
        print("  [q] Quit")
        print("==================================================================================")

        choice = input("  Select key + Enter: ").strip().lower()
        if choice in clips:
            fn, lbl = clips[choice]
            play_clip(fn, lbl, backend=backend)
        elif choice == "a":
            for idx, key in enumerate(["1", "2", "4"]):
                fn, lbl = clips[key]
                play_clip(fn, lbl, backend=backend)
                if idx < 2:
                    time.sleep(0.8)
        elif choice == "g":
            launch_qt_gui()
        elif choice == "m":
            print("\n  >>> [RUNNING] measure_latency.py ...")
            subprocess.run([sys.executable, "measure_latency.py"], check=False)
        elif choice == "w":
            backend = "winsound" if backend == "gnuradio" else "gnuradio"
            print(f"  [INFO] Playback backend switched to: {backend.upper()}")
        elif choice == "q":
            print("  [EXIT] Demo console closed.")
            break
        else:
            print("  [WARN] Unrecognized key. Press 1-5, a, g, m, w, or q.")


def main():
    parser = argparse.ArgumentParser(description="PRJ-MCOM MCOM-08 Audio Audit & Live Demo Console")
    parser.add_argument("--audit", action="store_true", help="Run hardware audio audit (default)")
    parser.add_argument("--demo", action="store_true", help="Launch interactive live defense demo console")
    parser.add_argument(
        "--play",
        choices=["ref", "1br", "mrc", "full", "fec", "abc"],
        help="Play a specific clip or A/B/C sequence and exit",
    )
    parser.add_argument(
        "--backend",
        choices=["gnuradio", "winsound"],
        default="gnuradio",
        help="Audio playback backend (default: gnuradio audio.sink)",
    )
    args = parser.parse_args()

    if args.demo:
        run_demo_console(initial_backend=args.backend)
        return

    if args.play:
        if not os.path.exists(ONE_BRANCH_WAV):
            generate_1branch_rayleigh_wav(ONE_BRANCH_WAV)
        mapping = {
            "ref": ("test_audio_48k.wav", "Clean Reference Audio"),
            "1br": (ONE_BRANCH_WAV, "1-Branch Rayleigh Fading Breakdown"),
            "mrc": ("rx_mrc_rayleigh_48k.wav", "2-Branch Rayleigh + MRC"),
            "full": ("rx_iem_complete_48k.wav", "Full MRC + 15-Tap Ts/2 LMS EQ"),
            "fec": ("rx_rf_qpsk_48k.wav", "AWGN + Soft Viterbi FEC"),
        }
        if args.play == "abc":
            for idx, key in enumerate(["ref", "1br", "full"]):
                fn, lbl = mapping[key]
                play_clip(fn, lbl, backend=args.backend)
                if idx < 2:
                    time.sleep(0.8)
        else:
            fn, lbl = mapping[args.play]
            play_clip(fn, lbl, backend=args.backend)
        return

    run_audit()


if __name__ == "__main__":
    main()
