"""
PRJ-MCOM: Automated Headless QPSK BER Sweep Testbed over AWGN Channel (GNU Radio 3.10)
Course: 61ECE314 — Mobile Communications (VGU)
Task: MCOM-04 (GATE-3 Deliverable) | Author: Thuy Tien
"""

import time
import numpy as np
import scipy.special as sp
import matplotlib.pyplot as plt
from gnuradio import gr, blocks, digital, filter, analog, fec
from gnuradio.filter import firdes

# Shared physical-layer parameters (aligned with rf_qpsk_link.py)
SPS = 4
SYM_RATE = 416000
SAMP_RATE = SPS * SYM_RATE
NTAPS = 45
ALPHA = 0.35
QPSK_CONST = digital.constellation_qpsk().base()

# Convolutional FEC parameters (K=7, R=1/2, polynomials 171/133 octal)
FEC_FRAME_SIZE = 4096
FEC_K = 7
FEC_RATE = 2
FEC_POLYS = [0o171, 0o133]

# Filter/loop stabilization warm-up length (in symbols)
WARMUP_SYMS = 2000


def measure_tx_sample_power(num_symbols=10000):
    """Measure steady-state complex sample power after Tx RRC interpolation filter."""
    rng = np.random.default_rng(0)
    chunks = rng.integers(0, 4, num_symbols, dtype=np.uint8)
    tb = gr.top_block()
    src = blocks.vector_source_b(chunks.tolist(), False)
    mod = digital.chunks_to_symbols_bc(QPSK_CONST.points(), 1)
    rrc_tx = filter.interp_fir_filter_ccf(
        SPS, firdes.root_raised_cosine(SPS, SAMP_RATE, SYM_RATE, ALPHA, NTAPS)
    )
    snk = blocks.vector_sink_c()

    tb.connect(src, mod, rrc_tx, snk)
    tb.run()

    tx_wave = np.array(snk.data())
    return float(np.mean(np.abs(tx_wave[200:-200]) ** 2))


def encode_convolutional(info_bits):
    """Encode binary bits {0,1} with K=7, R=1/2 convolutional encoder in GNU Radio."""
    cc_enc = fec.cc_encoder_make(
        FEC_FRAME_SIZE, FEC_K, FEC_RATE, FEC_POLYS, 0, fec.CC_STREAMING, False
    )
    tb = gr.top_block()
    src = blocks.vector_source_b(info_bits.tolist(), False)
    enc = fec.encoder(cc_enc, gr.sizeof_char, gr.sizeof_char)
    snk = blocks.vector_sink_b()

    tb.connect(src, enc, snk)
    tb.run()
    return np.array(snk.data(), dtype=np.uint8)


def run_gnuradio_qpsk_channel(tx_chunks, eb_n0_db, p_sig_sample, eff_bits_per_sym, seed):
    """Run headless GNU Radio QPSK chain: Mod -> Tx RRC -> AWGN -> AGC -> Rx RRC -> Sync -> Costas."""
    eb_n0_lin = 10.0 ** (eb_n0_db / 10.0)
    eb_energy = (p_sig_sample * SPS) / eff_bits_per_sym
    noise_amp = float(np.sqrt(eb_energy / eb_n0_lin))

    tb = gr.top_block()
    src = blocks.vector_source_b(tx_chunks.tolist(), False)
    mod = digital.chunks_to_symbols_bc(QPSK_CONST.points(), 1)
    rrc_tx = filter.interp_fir_filter_ccf(
        SPS, firdes.root_raised_cosine(SPS, SAMP_RATE, SYM_RATE, ALPHA, NTAPS)
    )
    noise = analog.noise_source_c(analog.GR_GAUSSIAN, noise_amp, int(seed))
    add = blocks.add_vcc(1)
    agc = analog.agc_cc(1e-4, 1.0, 1.0, 65536)
    rrc_rx = filter.fir_filter_ccf(
        1, firdes.root_raised_cosine(1, SAMP_RATE, SYM_RATE, ALPHA, NTAPS)
    )
    sym_sync = digital.symbol_sync_cc(
        digital.TED_GARDNER, SPS, 0.003, 1.0, 1.0, 1.5, 1,
        QPSK_CONST, digital.IR_MMSE_8TAP, 128, []
    )
    costas = digital.costas_loop_cc(0.001, 4, False)
    snk = blocks.vector_sink_c()

    tb.connect(src, mod, rrc_tx, (add, 0))
    tb.connect(noise, (add, 1))
    tb.connect(add, agc, rrc_rx, sym_sync, costas, snk)
    tb.run()
    return np.array(snk.data())


def align_rx_symbols(rx_syms, tx_chunks, warmup=WARMUP_SYMS):
    """Discard warm-up transients, find symbol lag, and resolve Costas 90-deg ambiguity."""
    tx_syms_ref = np.array(QPSK_CONST.points())[tx_chunks]
    rx_trim = rx_syms[warmup:]
    seg = rx_trim[:2000]

    search_start = max(0, warmup - 200)
    search_end = min(len(tx_syms_ref), warmup + len(seg) + 200)

    best_corr = -1e18
    best_rot = 0
    best_lag = warmup

    for rot_k in range(4):
        c = np.correlate(tx_syms_ref[search_start:search_end], seg * (1j ** rot_k), mode='valid')
        idx = int(np.argmax(np.real(c)))
        if np.real(c[idx]) > best_corr:
            best_corr = float(np.real(c[idx]))
            best_rot = rot_k
            best_lag = search_start + idx

    n_cmp = min(len(rx_trim), len(tx_syms_ref) - best_lag)
    rx_aligned = rx_trim[:n_cmp] * (1j ** best_rot)
    return rx_aligned, best_lag, n_cmp


def demodulate_uncoded_qpsk(rx_aligned):
    """Hard-decision QPSK slicer matching digital.constellation_qpsk() mapping."""
    b_msb = (rx_aligned.imag > 0).astype(np.uint8)
    b_lsb = (rx_aligned.real > 0).astype(np.uint8)

    rx_bits = np.empty(2 * len(rx_aligned), dtype=np.uint8)
    rx_bits[0::2] = b_msb
    rx_bits[1::2] = b_lsb
    return rx_bits


def decode_viterbi_soft(rx_aligned):
    """Soft-decision Viterbi decoding using GNU Radio fec.cc_decoder_make via extended_decoder."""
    soft_bits = np.empty(2 * len(rx_aligned), dtype=np.float32)
    soft_bits[0::2] = rx_aligned.imag
    soft_bits[1::2] = rx_aligned.real

    # Normalize soft symbol amplitude for fec.extended_decoder float_to_uchar(scale=48)
    norm_scale = 1.0 / max(float(np.mean(np.abs(soft_bits))), 1e-6)
    soft_scaled = (soft_bits * norm_scale).astype(np.float32)

    cc_dec = fec.cc_decoder_make(
        FEC_FRAME_SIZE, FEC_K, FEC_RATE, FEC_POLYS, 0, -1, fec.CC_STREAMING, False
    )
    tb = gr.top_block()
    src = blocks.vector_source_f(soft_scaled.tolist(), False)
    dec = fec.extended_decoder(
        cc_dec, threading='none', ann=None, puncpat='11', integration_period=10000
    )
    snk = blocks.vector_sink_b()

    tb.connect(src, dec, snk)
    tb.run()
    return np.array(snk.data(), dtype=np.uint8)


def simulate_batch(eb_n0_db, n_info_bits, p_sig_sample, coded, seed):
    """Run one GNU Radio simulation batch and return (bit_errors, evaluated_bits)."""
    rng = np.random.default_rng(seed)
    # Round to a multiple of FEC_FRAME_SIZE so streaming encoder outputs complete blocks
    n_info_aligned = max(FEC_FRAME_SIZE, (n_info_bits // FEC_FRAME_SIZE) * FEC_FRAME_SIZE)
    info_bits = rng.integers(0, 2, n_info_aligned, dtype=np.uint8)

    if coded:
        coded_bits = encode_convolutional(info_bits)
        tx_chunks = (coded_bits[0::2] << 1) | coded_bits[1::2]
        eff_bits_per_sym = 2.0 / FEC_RATE  # 1.0 info bit per QPSK symbol for R=1/2
    else:
        tx_chunks = (info_bits[0::2] << 1) | info_bits[1::2]
        eff_bits_per_sym = 2.0             # 2.0 info bits per QPSK symbol

    rx_syms = run_gnuradio_qpsk_channel(
        tx_chunks, eb_n0_db, p_sig_sample, eff_bits_per_sym, seed=seed
    )
    rx_aligned, lag, n_cmp = align_rx_symbols(rx_syms, tx_chunks)

    if coded:
        dec_bits = decode_viterbi_soft(rx_aligned)
        # Skip initial Viterbi traceback convergence and trailing partial block
        skip_head, skip_tail = 500, 200
        if len(dec_bits) <= skip_head + skip_tail:
            return 0, 0
        rx_eval = dec_bits[skip_head:-skip_tail]
        tx_eval = info_bits[lag + skip_head : lag + len(dec_bits) - skip_tail]
    else:
        rx_eval = demodulate_uncoded_qpsk(rx_aligned)
        tx_eval = info_bits[2 * lag : 2 * (lag + n_cmp)]

    n_eval = min(len(tx_eval), len(rx_eval))
    errors = int(np.sum(tx_eval[:n_eval] != rx_eval[:n_eval]))
    return errors, n_eval


def measure_ber_point(eb_n0_db, p_sig_sample, coded, min_bits=200000, target_errors=100, max_bits=3500000):
    """Adaptive Monte Carlo sweep point ensuring >= min_bits and up to target_errors."""
    total_bits = 0
    total_errors = 0
    # Start slightly above min_bits so one batch satisfies min_bits after warm-up trim
    batch_size = max(min_bits + 16384, 131072)
    batch_idx = 0

    while total_bits < min_bits or (total_errors < target_errors and total_bits < max_bits):
        remaining = max_bits - total_bits
        if remaining < FEC_FRAME_SIZE * 2:
            break
        cur_batch = min(batch_size, remaining)
        seed = (10000 if coded else 1000) + int(round(eb_n0_db * 100)) + batch_idx * 37
        errs, n_eval = simulate_batch(eb_n0_db, cur_batch, p_sig_sample, coded, seed)
        total_errors += errs
        total_bits += n_eval
        batch_idx += 1

        # At high SNR with 0 errors after large batch, cap further effort cleanly
        if total_bits >= 1200000 and total_errors == 0:
            break
        batch_size = min(batch_size * 2, 1600000)

    ber = total_errors / total_bits if total_bits > 0 else 0.0
    return ber, total_errors, total_bits


def interpolate_snr_at_ber(snr_db_arr, ber_arr, target_ber=1e-4):
    """Log-linear interpolation to find Eb/N0 (dB) where BER crosses target_ber."""
    valid = [(s, b) for s, b in zip(snr_db_arr, ber_arr) if b > 0]
    for i in range(len(valid) - 1):
        s1, b1 = valid[i]
        s2, b2 = valid[i + 1]
        if (b1 >= target_ber >= b2) or (b1 <= target_ber <= b2):
            y1, y2, yt = np.log10(b1), np.log10(b2), np.log10(target_ber)
            frac = (yt - y1) / (y2 - y1)
            return float(s1 + frac * (s2 - s1))
    return None


if __name__ == '__main__':
    t_start = time.time()
    print("====================================================================================")
    print("  PRJ-MCOM GATE-3: GNU RADIO HEADLESS QPSK BER SWEEP TESTBED (UNCODED vs FEC K=7)  ")
    print("  Author: Thuy Tien | Mobile Communications (61ECE314, VGU)                        ")
    print("====================================================================================")

    p_sig_sample = measure_tx_sample_power()
    print(f"[INFO] Calibrated Tx RRC sample power: P_sig = {p_sig_sample:.4f} (SPS={SPS}, alpha={ALPHA})")

    eb_n0_range = np.arange(0, 13, 1, dtype=float)
    uncoded_ber, uncoded_errs, uncoded_bits = [], [], []
    coded_ber, coded_errs, coded_bits = [], [], []

    print("\n[1/2] Sweeping Uncoded QPSK (GNU Radio: RRC -> AWGN -> AGC -> Gardner -> Costas)...")
    print("------------------------------------------------------------------------------------")
    print("| Eb/N0 (dB) | Evaluated Bits | Bit Errors | Empirical BER | Theory Q-func |  dB Err |")
    print("------------------------------------------------------------------------------------")
    max_db_err_0_8 = 0.0
    for snr in eb_n0_range:
        ber, errs, n_bits = measure_ber_point(
            snr, p_sig_sample, coded=False, min_bits=200000, target_errors=100, max_bits=2500000
        )
        uncoded_ber.append(ber)
        uncoded_errs.append(errs)
        uncoded_bits.append(n_bits)

        theory = 0.5 * sp.erfc(np.sqrt(10.0 ** (snr / 10.0)))
        if 0.0 < ber < 0.5:
            inv_snr_db = 10.0 * np.log10((sp.erfcinv(2.0 * ber)) ** 2)
            db_err = abs(snr - inv_snr_db)
            if snr <= 8.0:
                max_db_err_0_8 = max(max_db_err_0_8, db_err)
            err_str = f"{db_err:5.2f} dB"
        else:
            err_str = "  N/A   "
        print(f"|   {snr:5.1f}    |  {n_bits:12,d}  | {errs:10,d} |  {ber:11.4e}  |  {theory:11.4e}  | {err_str} |")
    print("------------------------------------------------------------------------------------")

    print("\n[2/2] Sweeping Coded QPSK FEC (K=7, R=1/2, polys=[171,133], Soft Viterbi)...")
    print("------------------------------------------------------------------------------------")
    print("| Eb/N0 (dB) | Evaluated Bits | Bit Errors |   Coded BER   |      Status             |")
    print("------------------------------------------------------------------------------------")
    for snr in eb_n0_range:
        # Above 5 dB, verify >= 120k bits per point; stop early on 0 errors at ultra-high SNR
        if snr >= 6.0 and len(coded_errs) >= 2 and coded_errs[-1] == 0 and coded_errs[-2] == 0:
            ber, errs, n_bits = measure_ber_point(
                snr, p_sig_sample, coded=True, min_bits=120000, target_errors=1, max_bits=135168
            )
        else:
            ber, errs, n_bits = measure_ber_point(
                snr, p_sig_sample, coded=True, min_bits=200000, target_errors=100, max_bits=3500000
            )
        coded_ber.append(ber)
        coded_errs.append(errs)
        coded_bits.append(n_bits)
        status = f"Error-free (<{1.0/n_bits:.1e})" if errs == 0 else "Measured"
        print(f"|   {snr:5.1f}    |  {n_bits:12,d}  | {errs:10,d} |  {ber:11.4e}  | {status:<23} |")
    print("------------------------------------------------------------------------------------")

    # Quantitative acceptance verification
    snr_unc_1e4 = interpolate_snr_at_ber(eb_n0_range, uncoded_ber, 1e-4)
    snr_cod_1e4 = interpolate_snr_at_ber(eb_n0_range, coded_ber, 1e-4)
    coding_gain = (snr_unc_1e4 - snr_cod_1e4) if (snr_unc_1e4 and snr_cod_1e4) else None

    print("\n=== QUANTITATIVE ACCEPTANCE CRITERIA (MCOM-04) ===")
    print(f"1. Uncoded vs Theory max margin (0-8 dB): {max_db_err_0_8:.3f} dB  (Target: <= 0.500 dB) -> {'PASS' if max_db_err_0_8 <= 0.5 else 'FAIL'}")
    if coding_gain is not None:
        print(f"2. Eb/N0 @ BER=1e-4: Uncoded = {snr_unc_1e4:.2f} dB | Coded FEC = {snr_cod_1e4:.2f} dB")
        print(f"3. Measured FEC Coding Gain @ BER=1e-4:   {coding_gain:.2f} dB   (Target: >= 2.00 dB)  -> {'PASS' if coding_gain >= 2.0 else 'FAIL'}")

    # Plot IEEE-standard comparison curves
    eb_n0_fine = np.linspace(0, 12, 200)
    theory_fine = 0.5 * sp.erfc(np.sqrt(10.0 ** (eb_n0_fine / 10.0)))

    unc_mask = np.array(uncoded_ber) > 0
    cod_mask = np.array(coded_ber) > 0

    plt.figure(figsize=(9.5, 6.8))
    plt.semilogy(
        eb_n0_fine, theory_fine, 'k--', linewidth=1.8,
        label=r'Theory Uncoded QPSK: $P_b = Q(\sqrt{2E_b/N_0})$'
    )
    plt.semilogy(
        eb_n0_range[unc_mask], np.array(uncoded_ber)[unc_mask],
        'ro-', linewidth=1.8, markersize=6.5,
        label='Uncoded QPSK (GNU Radio: RRC + Gardner + Costas)'
    )
    plt.semilogy(
        eb_n0_range[cod_mask], np.array(coded_ber)[cod_mask],
        'bs-', linewidth=2.0, markersize=6.5,
        label=r'Coded QPSK FEC ($K=7, R=1/2$, Soft Viterbi)'
    )

    # Highlight coding gain at BER = 1e-4
    plt.axhline(1e-4, color='gray', linestyle=':', linewidth=1.2)
    if coding_gain is not None:
        plt.annotate(
            '', xy=(snr_cod_1e4, 1e-4), xytext=(snr_unc_1e4, 1e-4),
            arrowprops=dict(arrowstyle='<->', color='darkgreen', lw=2.0)
        )
        plt.text(
            0.5 * (snr_cod_1e4 + snr_unc_1e4), 1.45e-4,
            f'Coding Gain = {coding_gain:.2f} dB\n@ BER = $10^{{-4}}$',
            ha='center', va='bottom', fontsize=10, fontweight='bold', color='darkgreen',
            bbox=dict(boxstyle='round,pad=0.3', facecolor='white', edgecolor='darkgreen', alpha=0.9)
        )

    plt.title('AWGN BER Performance: Uncoded vs. Convolutional FEC QPSK (GNU Radio 3.10)', fontsize=12.5, fontweight='bold')
    plt.xlabel(r'$E_b/N_0$ (dB)', fontsize=11)
    plt.ylabel('Bit Error Rate (BER)', fontsize=11)
    plt.grid(True, which='both', linestyle='--', alpha=0.55)
    plt.ylim([1e-6, 1.0])
    plt.xlim([-0.2, 12.2])
    plt.legend(fontsize=10, loc='lower left')
    plt.tight_layout()

    plt.savefig('awgn_ber_qpsk.png', dpi=300)
    plt.savefig('awgn_ber_qpsk.pdf')
    plt.close()

    print(f"\n[SUCCESS] Saved awgn_ber_qpsk.png and awgn_ber_qpsk.pdf in {time.time() - t_start:.1f}s.")
