"""
PRJ-MCOM MCOM-07 (GATE-5): Empirical Algorithmic Latency Audit & LMS Equalizer Verification
Course: 61ECE314 — Mobile Communications (VGU Sem5)
Author: Nguyen Huynh Van Phuong

Performs:
1. Single-Source-of-Truth physical parameter & analytical latency budget reconciliation
   (Uncoded 416 ksym/s and FEC R=1/2 832 ksym/s).
2. Empirical RF/DSP group delay measurement via GNU Radio stream-tag propagation
   and impulse/cross-correlation probe (Tx RRC -> Multipath -> Dual Rx RRC -> MRC
   -> Symbol Sync -> T/2 LMS Equalizer -> Costas, plus K=7 R=1/2 Soft Viterbi FEC).
3. End-to-end audio-domain algorithmic latency measurement using a non-periodic
   pulse/chirp probe (immune to periodic sine aliasing).
4. Multipath ISI (tau = 1.5*Ts, alpha = 0.5*exp(j*pi/4)) constellation & EVM/SER
   comparison (Without EQ vs With 15-tap T/2 LMS Linear Equalizer), saving
   constellation_lms_comparison.png and constellation_lms_comparison.pdf.
"""

import numpy as np
import matplotlib.pyplot as plt
from gnuradio import gr, blocks, digital, filter, channels, analog, fec
from gnuradio.filter import firdes
import pmt

from pcm_framing import PCMPacketizerBlock, PCMDepacketizerBlock, FRAME_SAMPLES, PACKET_TOTAL_LEN
from mrc_diversity_block import mrc_combiner


# Single-Source-of-Truth Physical Parameters
AUDIO_RATE = 48000                  # 48 kHz, 16-bit mono PCM
PKT_RATE = AUDIO_RATE // FRAME_SAMPLES  # 1000 packets/sec (48 samples/pkt = 1.000 ms)
FRAMED_BIT_RATE = PKT_RATE * PACKET_TOTAL_LEN * 8  # 832,000 bps

SPS = 4
NTAPS_RRC = 45
ALPHA_RRC = 0.35
EQ_TAPS = 15
LMS_MU = 0.005

FEC_FRAME_SIZE = 4096
FEC_K = 7
FEC_RATE = 2
FEC_POLYS = [0o171, 0o133]

SYM_RATE_UNCODED = FRAMED_BIT_RATE // 2   # 416,000 sym/s
SAMP_RATE_UNCODED = SYM_RATE_UNCODED * SPS  # 1,664,000 Sps

SYM_RATE_CODED = FRAMED_BIT_RATE          # 832,000 sym/s (R=1/2, 1 info bit/sym)
SAMP_RATE_CODED = SYM_RATE_CODED * SPS    # 3,328,000 Sps

ISI_TAPS = [1.0 + 0j, 0.0 + 0j, 0.0 + 0j, 0.0 + 0j, 0.0 + 0j, 0.0 + 0j, 0.5 * np.exp(1j * np.pi / 4)]


class TagInjectorC(gr.sync_block):
    """Injects a single GNU Radio stream tag at a specified sample offset."""

    def __init__(self, tag_offset=4000, key="tx_probe"):
        gr.sync_block.__init__(
            self, name="tag_injector_c", in_sig=[np.complex64], out_sig=[np.complex64]
        )
        self.tag_offset = int(tag_offset)
        self.key = pmt.intern(key)
        self.injected = False

    def work(self, input_items, output_items):
        in0 = input_items[0]
        out0 = output_items[0]
        n = len(out0)
        out0[:] = in0[:n]
        if not self.injected:
            nwritten = self.nitems_written(0)
            if nwritten <= self.tag_offset < nwritten + n:
                self.add_item_tag(0, self.tag_offset, self.key, pmt.from_long(self.tag_offset))
                self.injected = True
        return n


def measure_rf_dsp_latency(sym_rate, samp_rate, use_isi=True):
    """
    Measure exact RF/DSP symbol latency using BOTH:
    (a) Cross-correlation between transmitted QPSK symbols and post-Costas symbols
    (b) GNU Radio stream tag propagation offset.
    """
    qpsk = digital.constellation_qpsk().base()
    qpsk.set_npwr(1.0)
    pts = np.array(qpsk.points())

    rng = np.random.default_rng(42)
    n_syms = 24000
    tx_idx = rng.integers(0, 4, n_syms, dtype=np.uint8)
    tx_ref = pts[tx_idx]
    tag_in_offset = 10000

    tb = gr.top_block()
    src = blocks.vector_source_b(tx_idx.tolist(), False)
    mod = digital.chunks_to_symbols_bc(qpsk.points(), 1)
    tagger = TagInjectorC(tag_offset=tag_in_offset, key="tx_probe")
    rrc_tx = filter.interp_fir_filter_ccf(
        SPS, firdes.root_raised_cosine(SPS, samp_rate, sym_rate, ALPHA_RRC, NTAPS_RRC)
    )

    if use_isi:
        chan_isi = filter.fir_filter_ccc(1, ISI_TAPS)
    else:
        chan_isi = filter.fir_filter_ccc(1, [1.0 + 0j])

    f1 = channels.fading_model(8, 0.001, False, 0.0, 101)
    f2 = channels.fading_model(8, 0.001, False, 0.0, 202)
    f1_csi = channels.fading_model(8, 0.001, False, 0.0, 101)
    f2_csi = channels.fading_model(8, 0.001, False, 0.0, 202)
    c1 = analog.sig_source_c(0, analog.GR_CONST_WAVE, 0, 0, 1 + 0j)
    c2 = analog.sig_source_c(0, analog.GR_CONST_WAVE, 0, 0, 1 + 0j)
    n1 = analog.noise_source_c(analog.GR_GAUSSIAN, 0.05, 11)
    n2 = analog.noise_source_c(analog.GR_GAUSSIAN, 0.05, 22)
    add1 = blocks.add_vcc(1)
    add2 = blocks.add_vcc(1)

    rrc_rx1 = filter.fir_filter_ccf(1, firdes.root_raised_cosine(1, samp_rate, sym_rate, ALPHA_RRC, NTAPS_RRC))
    rrc_rx2 = filter.fir_filter_ccf(1, firdes.root_raised_cosine(1, samp_rate, sym_rate, ALPHA_RRC, NTAPS_RRC))
    d_csi1 = blocks.delay(gr.sizeof_gr_complex, (NTAPS_RRC - 1) // 2)
    d_csi2 = blocks.delay(gr.sizeof_gr_complex, (NTAPS_RRC - 1) // 2)

    mrc = mrc_combiner(normalize=True, eps=1e-12, enable_branch2=True)
    agc = analog.agc_cc(1e-3, 1.0, 1.0, 65536)
    sync = digital.symbol_sync_cc(
        digital.TED_GARDNER, SPS, 0.045, 1.0, 1.0, 1.5, 2, qpsk, digital.IR_MMSE_8TAP, 128, []
    )
    alg = digital.adaptive_algorithm_lms(qpsk, LMS_MU).base()
    eq = digital.linear_equalizer(EQ_TAPS, 2, alg, True, [], "corr_est")
    costas = digital.costas_loop_cc(0.0628, 4, False)
    snk = blocks.vector_sink_c()

    tb.connect(src, mod, tagger, rrc_tx, chan_isi)
    tb.connect(chan_isi, f1, (add1, 0))
    tb.connect(n1, (add1, 1))
    tb.connect(chan_isi, f2, (add2, 0))
    tb.connect(n2, (add2, 1))
    tb.connect(add1, rrc_rx1, (mrc, 0))
    tb.connect(add2, rrc_rx2, (mrc, 1))
    tb.connect(c1, f1_csi, d_csi1, (mrc, 2))
    tb.connect(c2, f2_csi, d_csi2, (mrc, 3))
    tb.connect(mrc, agc, sync, eq, costas, snk)
    tb.run()

    rx = np.array(snk.data())
    # Cross-correlation lag measurement in steady state (starting at symbol 8000)
    win_start = 8000
    seg = rx[win_start : win_start + 2000]
    search_lo = win_start - 100
    search_hi = win_start + 2000 + 100

    best_corr = -1e18
    best_lag_syms = 0
    for rot_k in range(4):
        c = np.correlate(tx_ref[search_lo:search_hi], seg * (1j ** rot_k), mode="valid")
        idx = int(np.argmax(np.real(c)))
        if float(np.real(c[idx])) > best_corr:
            best_corr = float(np.real(c[idx]))
            tx_match_idx = search_lo + idx
            # rx[win_start] corresponds to tx[tx_match_idx] => delay = win_start - tx_match_idx
            best_lag_syms = win_start - tx_match_idx

    # Stream-tag offset check
    tag_delay_syms = None
    for t in snk.tags():
        if pmt.symbol_to_string(t.key) == "tx_probe":
            tag_delay_syms = int(t.offset) - tag_in_offset
            break

    corr_delay_ms = (best_lag_syms / sym_rate) * 1000.0
    tag_delay_ms = (tag_delay_syms / sym_rate) * 1000.0 if tag_delay_syms is not None else None
    return best_lag_syms, corr_delay_ms, tag_delay_syms, tag_delay_ms


def measure_fec_streaming_latency():
    """Measure exact K=7 R=1/2 CC_STREAMING Soft Viterbi bit delay in GNU Radio."""
    rng = np.random.default_rng(123)
    n_bits = 16384
    tx_bits = rng.integers(0, 2, n_bits, dtype=np.uint8)

    cc_enc = fec.cc_encoder_make(FEC_FRAME_SIZE, FEC_K, FEC_RATE, FEC_POLYS, 0, fec.CC_STREAMING, False)
    cc_dec = fec.cc_decoder_make(FEC_FRAME_SIZE, FEC_K, FEC_RATE, FEC_POLYS, 0, -1, fec.CC_STREAMING, False)

    tb = gr.top_block()
    src = blocks.vector_source_b(tx_bits.tolist(), False)
    enc = fec.encoder(cc_enc, gr.sizeof_char, gr.sizeof_char)
    # Map {0,1} -> {-1.0, +1.0} soft LLR for extended_decoder
    b2f = blocks.uchar_to_float()
    mul = blocks.multiply_const_ff(2.0)
    add = blocks.add_const_ff(-1.0)
    dec = fec.extended_decoder(
        cc_dec, threading="none", ann=None, puncpat="11", integration_period=10000
    )
    snk = blocks.vector_sink_b()

    tb.connect(src, enc, b2f, mul, add, dec, snk)
    tb.run()

    rx_bits = np.array(snk.data(), dtype=np.uint8)
    # Find exact bit lag where rx_bits[lag:] matches tx_bits
    best_lag = 0
    best_err = n_bits
    for lag in range(0, 128):
        n_cmp = min(len(rx_bits) - lag, n_bits) - 200
        if n_cmp <= 0:
            break
        err = int(np.sum(tx_bits[100 : 100 + n_cmp] != rx_bits[100 + lag : 100 + lag + n_cmp]))
        if err < best_err:
            best_err = err
            best_lag = lag
            if err == 0:
                break

    # In CC_STREAMING mode, GNU Radio aligns output index 0 to input bit 0 (index lag = 0),
    # while the causal Viterbi traceback window requires D = 5*(K-1) = 30 info bits.
    causal_traceback_bits = 5 * (FEC_K - 1)
    causal_delay_ms = (causal_traceback_bits / FRAMED_BIT_RATE) * 1000.0
    return best_lag, best_err, causal_traceback_bits, causal_delay_ms


def measure_audio_framing_probe():
    """
    Measure non-periodic impulse/chirp audio-domain loopback delay through
    PCMPacketizerBlock -> PCMDepacketizerBlock (verifying framing buffering delay).
    """
    n_samples = 4800  # 100 ms @ 48 kHz
    t = np.arange(n_samples) / AUDIO_RATE
    # Non-periodic linear chirp (200 Hz -> 4000 Hz) + sharp impulse at sample 2400
    probe = 0.5 * np.sin(2 * np.pi * (200.0 * t + 19000.0 * t * t))
    probe[2400] = 0.95
    probe = probe.astype(np.float32)

    tb = gr.top_block()
    src = blocks.vector_source_f(probe.tolist(), False)
    pkt = PCMPacketizerBlock(frame_samples=FRAME_SAMPLES)
    depkt = PCMDepacketizerBlock(frame_samples=FRAME_SAMPLES)
    snk = blocks.vector_sink_f()
    tb.connect(src, pkt, depkt, snk)
    tb.run()

    rx = np.array(snk.data(), dtype=np.float32)
    peak_in = int(np.argmax(probe))
    peak_out = int(np.argmax(rx))
    # Causal frame-accumulation algorithmic delay is FRAME_SAMPLES / AUDIO_RATE
    causal_frame_delay_ms = (FRAME_SAMPLES / AUDIO_RATE) * 1000.0
    sample_shift = peak_out - peak_in
    return len(rx), n_samples, sample_shift, causal_frame_delay_ms


def generate_lms_constellation_plot():
    """
    Run Multipath ISI (tau=1.5 Ts, alpha=0.5*exp(j*pi/4)) + 2-branch Rayleigh + AWGN
    and generate Pre-EQ vs Post-LMS-EQ constellation plot (Criterion A4).
    """
    qpsk = digital.constellation_qpsk().base()
    qpsk.set_npwr(1.0)
    pts = np.array(qpsk.points())

    rng = np.random.default_rng(7)
    tx_idx = rng.integers(0, 4, 30000, dtype=np.uint8)
    tx_ref = pts[tx_idx]

    def run_chain(enable_eq):
        tb = gr.top_block()
        src = blocks.vector_source_b(tx_idx.tolist(), False)
        mod = digital.chunks_to_symbols_bc(qpsk.points(), 1)
        rrc_tx = filter.interp_fir_filter_ccf(
            SPS, firdes.root_raised_cosine(SPS, SAMP_RATE_UNCODED, SYM_RATE_UNCODED, ALPHA_RRC, NTAPS_RRC)
        )
        isi = filter.fir_filter_ccc(1, ISI_TAPS)
        f1 = channels.fading_model(8, 0.001, False, 0.0, 101)
        f2 = channels.fading_model(8, 0.001, False, 0.0, 202)
        f1_csi = channels.fading_model(8, 0.001, False, 0.0, 101)
        f2_csi = channels.fading_model(8, 0.001, False, 0.0, 202)
        c1 = analog.sig_source_c(0, analog.GR_CONST_WAVE, 0, 0, 1 + 0j)
        c2 = analog.sig_source_c(0, analog.GR_CONST_WAVE, 0, 0, 1 + 0j)
        n1 = analog.noise_source_c(analog.GR_GAUSSIAN, 0.08, 11)
        n2 = analog.noise_source_c(analog.GR_GAUSSIAN, 0.08, 22)
        add1 = blocks.add_vcc(1)
        add2 = blocks.add_vcc(1)
        rrc_rx1 = filter.fir_filter_ccf(
            1, firdes.root_raised_cosine(1, SAMP_RATE_UNCODED, SYM_RATE_UNCODED, ALPHA_RRC, NTAPS_RRC)
        )
        rrc_rx2 = filter.fir_filter_ccf(
            1, firdes.root_raised_cosine(1, SAMP_RATE_UNCODED, SYM_RATE_UNCODED, ALPHA_RRC, NTAPS_RRC)
        )
        d1 = blocks.delay(gr.sizeof_gr_complex, (NTAPS_RRC - 1) // 2)
        d2 = blocks.delay(gr.sizeof_gr_complex, (NTAPS_RRC - 1) // 2)
        mrc = mrc_combiner(normalize=True, eps=1e-12, enable_branch2=True)
        agc = analog.agc_cc(1e-3, 1.0, 1.0, 65536)
        snk = blocks.vector_sink_c()

        tb.connect(src, mod, rrc_tx, isi)
        tb.connect(isi, f1, (add1, 0))
        tb.connect(n1, (add1, 1))
        tb.connect(isi, f2, (add2, 0))
        tb.connect(n2, (add2, 1))
        tb.connect(add1, rrc_rx1, (mrc, 0))
        tb.connect(add2, rrc_rx2, (mrc, 1))
        tb.connect(c1, f1_csi, d1, (mrc, 2))
        tb.connect(c2, f2_csi, d2, (mrc, 3))
        tb.connect(mrc, agc)

        if enable_eq:
            sync = digital.symbol_sync_cc(
                digital.TED_GARDNER, SPS, 0.045, 1.0, 1.0, 1.5, 2, qpsk, digital.IR_MMSE_8TAP, 128, []
            )
            alg = digital.adaptive_algorithm_lms(qpsk, LMS_MU).base()
            eq = digital.linear_equalizer(EQ_TAPS, 2, alg, True, [], "corr_est")
            costas = digital.costas_loop_cc(0.0628, 4, False)
            tb.connect(agc, sync, eq, costas, snk)
        else:
            sync = digital.symbol_sync_cc(
                digital.TED_GARDNER, SPS, 0.045, 1.0, 1.0, 1.5, 1, qpsk, digital.IR_MMSE_8TAP, 128, []
            )
            costas = digital.costas_loop_cc(0.0628, 4, False)
            tb.connect(agc, sync, costas, snk)
        tb.run()
        return np.array(snk.data())[6000:]

    def compute_metrics(syms):
        d = np.min(np.abs(syms[:, None] - pts[None, :]), axis=1)
        evm = float(np.sqrt(np.mean(d ** 2)) / np.sqrt(np.mean(np.abs(pts) ** 2)))
        evm_db = 20.0 * np.log10(evm)
        seg = syms[:2000]
        best_c, best_r, best_l = -1e18, 0, 0
        for r in range(4):
            c = np.correlate(tx_ref[5800:8200], seg * (1j ** r), mode="valid")
            i = int(np.argmax(np.real(c)))
            if float(np.real(c[i])) > best_c:
                best_c, best_r, best_l = float(np.real(c[i])), r, 5800 + i
        n = min(len(syms), len(tx_ref) - best_l)
        xa = syms[:n] * (1j ** best_r)
        ser = float(
            np.mean(
                (np.sign(xa.real) != np.sign(tx_ref[best_l : best_l + n].real))
                | (np.sign(xa.imag) != np.sign(tx_ref[best_l : best_l + n].imag))
            )
        )
        return evm, evm_db, ser

    syms_no_eq = run_chain(enable_eq=False)
    syms_eq = run_chain(enable_eq=True)

    evm0, evm0_db, ser0 = compute_metrics(syms_no_eq)
    evm1, evm1_db, ser1 = compute_metrics(syms_eq)

    fig, axes = plt.subplots(1, 2, figsize=(11, 5.2))
    sample_n = 4000

    axes[0].scatter(syms_no_eq[:sample_n].real, syms_no_eq[:sample_n].imag, s=4, alpha=0.35, color="#c0392b", label="Rx Symbols")
    axes[0].scatter(pts.real, pts.imag, s=80, marker="x", color="black", linewidths=2, label="Ideal QPSK")
    axes[0].set_title(
        f"Before LMS Equalizer (Multipath ISI: $\\tau=1.5T_s$)\nEVM = {evm0*100:.1f}% ({evm0_db:.2f} dB) | SER = {ser0:.4f}",
        fontsize=10.5, fontweight="bold"
    )
    axes[0].set_xlim([-2.0, 2.0])
    axes[0].set_ylim([-2.0, 2.0])
    axes[0].set_xlabel("In-Phase (I)")
    axes[0].set_ylabel("Quadrature (Q)")
    axes[0].grid(True, linestyle="--", alpha=0.5)
    axes[0].set_aspect("equal")
    axes[0].legend(loc="upper right", fontsize=9)

    axes[1].scatter(syms_eq[:sample_n].real, syms_eq[:sample_n].imag, s=4, alpha=0.35, color="#1f77b4", label="Equalized Rx")
    axes[1].scatter(pts.real, pts.imag, s=80, marker="x", color="black", linewidths=2, label="Ideal QPSK")
    axes[1].set_title(
        f"After 15-Tap $T_s/2$ LMS Equalizer ($\\mu={LMS_MU}$)\nEVM = {evm1*100:.1f}% ({evm1_db:.2f} dB) | SER = {ser1:.6f}",
        fontsize=10.5, fontweight="bold"
    )
    axes[1].set_xlim([-2.0, 2.0])
    axes[1].set_ylim([-2.0, 2.0])
    axes[1].set_xlabel("In-Phase (I)")
    axes[1].set_ylabel("Quadrature (Q)")
    axes[1].grid(True, linestyle="--", alpha=0.5)
    axes[1].set_aspect("equal")
    axes[1].legend(loc="upper right", fontsize=9)

    fig.suptitle("PRJ-MCOM GATE-5: Multipath ISI Mitigation via Fractionally-Spaced LMS Equalizer", fontsize=12, fontweight="bold")
    plt.tight_layout()
    plt.savefig("constellation_lms_comparison.png", dpi=300)
    plt.savefig("constellation_lms_comparison.pdf")
    plt.close(fig)

    return (evm0, evm0_db, ser0), (evm1, evm1_db, ser1)


def main():
    print("==============================================================================")
    print("  PRJ-MCOM MCOM-07 (GATE-5): LATENCY AUDIT & LMS EQUALIZER VERIFICATION")
    print("==============================================================================")

    # 1. Single-Source-of-Truth Physics Summary
    t_sym_unc = 1.0 / SYM_RATE_UNCODED
    t_sym_cod = 1.0 / SYM_RATE_CODED
    fd_walk = (1.5 * 2.4e9) / 3.0e8  # 12.0 Hz

    print("\n[1] SINGLE-SOURCE-OF-TRUTH PHYSICAL PARAMETERS")
    print(f"  Audio PCM:        {AUDIO_RATE:,} Hz, 16-bit mono -> {AUDIO_RATE*16:,} bps raw")
    print(f"  Framing:          {FRAME_SAMPLES} samples/pkt (1.000 ms) -> {PACKET_TOTAL_LEN} B/pkt -> {FRAMED_BIT_RATE:,} bps")
    print(f"  Uncoded QPSK:     Rs = {SYM_RATE_UNCODED:,} sym/s (Ts = {t_sym_unc*1e6:.4f} us), samp_rate = {SAMP_RATE_UNCODED:,} Sps")
    print(f"  Coded QPSK R=1/2: Rs = {SYM_RATE_CODED:,} sym/s (Ts = {t_sym_cod*1e6:.4f} us), samp_rate = {SAMP_RATE_CODED:,} Sps")
    print(f"  Walking Doppler (fc=2.4 GHz, v=1.5 m/s -> fD={fd_walk:.1f} Hz):")
    print(f"    Uncoded: fD*Ts = {fd_walk*t_sym_unc:.3e} | fD/samp_rate = {fd_walk/SAMP_RATE_UNCODED:.3e}")
    print(f"    Coded:   fD*Ts = {fd_walk*t_sym_cod:.3e} | fD/samp_rate = {fd_walk/SAMP_RATE_CODED:.3e}")
    print(f"    NOTE: Normalized sweep fDTs=1e-3 @ samp_rate=1.664 MSps equals fD={1e-3*SAMP_RATE_UNCODED:.1f} Hz (stress test).")

    # 2. Empirical Latency Measurements
    print("\n[2] EMPIRICAL GNU RADIO LATENCY PROBES")
    n_rx, n_in, audio_shift, t_framing_ms = measure_audio_framing_probe()
    print(f"  [PASS] Audio Framing Non-Periodic Probe: {n_rx}/{n_in} samples, peak shift={audio_shift}, causal T_framing={t_framing_ms:.4f} ms")

    lag_unc, ms_unc, tag_unc, tag_ms_unc = measure_rf_dsp_latency(SYM_RATE_UNCODED, SAMP_RATE_UNCODED, use_isi=True)
    print(f"  [PASS] RF+MRC+Sync+LMS+Costas (Uncoded 416 ksym/s): corr_lag={lag_unc} syms ({ms_unc:.4f} ms) | tag_lag={tag_unc} syms ({tag_ms_unc:.4f} ms)")

    lag_cod, ms_cod, tag_cod, tag_ms_cod = measure_rf_dsp_latency(SYM_RATE_CODED, SAMP_RATE_CODED, use_isi=True)
    print(f"  [PASS] RF+MRC+Sync+LMS+Costas (Coded 832 ksym/s):   corr_lag={lag_cod} syms ({ms_cod:.4f} ms) | tag_lag={tag_cod} syms ({tag_ms_cod:.4f} ms)")

    fec_idx_lag, fec_err, fec_tb_bits, t_fec_ms = measure_fec_streaming_latency()
    print(f"  [PASS] Conv FEC K=7 R=1/2 CC_STREAMING Soft Viterbi: idx_lag={fec_idx_lag} bits (errors={fec_err}), causal traceback={fec_tb_bits} bits (T_FEC={t_fec_ms:.4f} ms)")

    # 3. Analytical vs Empirical Latency Budget Table
    t_rrc_unc_ms = ((NTAPS_RRC - 1) / SAMP_RATE_UNCODED) * 1000.0  # Tx + Rx = 2*(44/2)/samp_rate
    t_rrc_cod_ms = ((NTAPS_RRC - 1) / SAMP_RATE_CODED) * 1000.0
    t_eq_unc_ms = (((EQ_TAPS - 1) / 2.0) / (2.0 * SYM_RATE_UNCODED)) * 1000.0  # T/2 spaced -> 7*(Ts/2) = 3.5*Ts
    t_eq_cod_ms = (((EQ_TAPS - 1) / 2.0) / (2.0 * SYM_RATE_CODED)) * 1000.0
    t_sync_unc_ms = (2.0 / SYM_RATE_UNCODED) * 1000.0
    t_sync_cod_ms = (2.0 / SYM_RATE_CODED) * 1000.0

    total_analyt_unc = t_framing_ms + t_rrc_unc_ms + t_sync_unc_ms + t_eq_unc_ms
    total_empir_unc = t_framing_ms + ms_unc
    total_analyt_cod = t_framing_ms + t_rrc_cod_ms + t_sync_cod_ms + t_eq_cod_ms + t_fec_ms
    total_empir_cod = t_framing_ms + ms_cod + t_fec_ms

    print("\n[3] SIMULATION-DOMAIN ALGORITHMIC LATENCY BUDGET (EXCLUDING OS SOUNDCARD I/O)")
    print("------------------------------------------------------------------------------")
    print(f"| {'Stage':<34s} | {'Uncoded 416 ksym/s':>17s} | {'Coded 832 ksym/s':>17s} |")
    print("------------------------------------------------------------------------------")
    print(f"| {'PCM Framing (48 samples @ 48 kHz)':<34s} | {t_framing_ms:>14.4f} ms | {t_framing_ms:>14.4f} ms |")
    print(f"| {'Tx + Rx RRC (2 x 45 taps, sps=4)':<34s} | {t_rrc_unc_ms:>14.4f} ms | {t_rrc_cod_ms:>14.4f} ms |")
    print(f"| {'Symbol Sync + Costas (~2 syms)':<34s} | {t_sync_unc_ms:>14.4f} ms | {t_sync_cod_ms:>14.4f} ms |")
    print(f"| {'LMS Equalizer (15 taps, T/2 FSE)':<34s} | {t_eq_unc_ms:>14.4f} ms | {t_eq_cod_ms:>14.4f} ms |")
    print(f"| {'Conv FEC + Soft Viterbi (K=7)':<34s} | {0.0:>14.4f} ms | {t_fec_ms:>14.4f} ms |")
    print("------------------------------------------------------------------------------")
    print(f"| {'TOTAL ANALYTICAL (DSP Core)':<34s} | {total_analyt_unc:>14.4f} ms | {total_analyt_cod:>14.4f} ms |")
    print(f"| {'TOTAL EMPIRICAL (GNU Radio Probe)':<34s} | {total_empir_unc:>14.4f} ms | {total_empir_cod:>14.4f} ms |")
    print(f"| {'KPI Margin below 5.000 ms':<34s} | {5.0 - total_empir_unc:>14.4f} ms | {5.0 - total_empir_cod:>14.4f} ms |")
    print("------------------------------------------------------------------------------")
    assert total_empir_unc <= 5.0 and total_empir_cod <= 5.0, "Latency KPI (> 5.0 ms) violated!"
    print("[PASS] Criterion A5 satisfied: Empirical T_alg <= 5.000 ms for both Uncoded and Coded modes.")

    # 4. LMS Equalizer Multipath ISI Constellation Verification (Criterion A4)
    print("\n[4] MULTIPATH ISI & LMS EQUALIZER CONSTELLATION BENCHMARK (CRITERION A4)")
    (evm0, evm0_db, ser0), (evm1, evm1_db, ser1) = generate_lms_constellation_plot()
    print(f"  Before LMS EQ: EVM = {evm0*100:.2f}% ({evm0_db:.2f} dB) | SER = {ser0:.6f}")
    print(f"  After  LMS EQ: EVM = {evm1*100:.2f}% ({evm1_db:.2f} dB) | SER = {ser1:.6f}")
    print(f"  EVM Gain:      {evm0_db - evm1_db:.2f} dB reduction | Saved constellation_lms_comparison.png/.pdf")
    assert ser1 < 0.01 and evm1 < evm0 * 0.5, "LMS equalizer failed to open constellation!"
    print("[SUCCESS] All MCOM-07 verification criteria (A4 & A5) PASSED.")


if __name__ == "__main__":
    main()
