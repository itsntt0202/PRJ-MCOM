"""
PRJ-MCOM: Multi-Doppler Rayleigh Fading & 2-Branch MRC Benchmark (GNU Radio 3.10)
Course: 61ECE314 — Mobile Communications (VGU Sem5)
Task: MCOM-06 (GATE-4 Deliverable) | Author: Thuy Tien

Sweeps Uncoded QPSK and Coded QPSK (K=7, R=1/2 Soft Viterbi) over 2-branch
Rayleigh fading (channels.fading_model) across normalized Doppler rates
fDTs in {1e-4, 1e-3, 1e-2}, comparing L=1 single-branch vs L=2 MRC diversity
using mrc_combiner imported directly from mrc_diversity_block.py.
"""

import time
import numpy as np
import scipy.special as sp
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from gnuradio import gr, blocks, digital, filter, channels, analog, fec
from gnuradio.filter import firdes

from mrc_diversity_block import mrc_combiner

# Shared physical-layer parameters (aligned with ber_sweep.py & measure_latency.py)
SPS = 4
NTAPS = 45
ALPHA = 0.35
QPSK_CONST = digital.constellation_qpsk().base()

SYM_RATE_UNCODED = 416000
SAMP_RATE_UNCODED = SPS * SYM_RATE_UNCODED  # 1,664,000 Sps

SYM_RATE_CODED = 832000
SAMP_RATE_CODED = SPS * SYM_RATE_CODED      # 3,328,000 Sps

# Convolutional FEC parameters (K=7, R=1/2, polynomials 171/133 octal)
FEC_FRAME_SIZE = 4096
FEC_K = 7
FEC_RATE = 2
FEC_POLYS = [0o171, 0o133]

# Normalized per-sample Doppler sweep values (stress-test parameters on fading_model)
FDTS_LIST = [1e-4, 1e-3, 1e-2]


def get_rrc_calibration(samp_rate, sym_rate):
    """Build Tx/Rx RRC taps and compute matched-filter gain and noise scaling."""
    rrc_tx_taps = firdes.root_raised_cosine(SPS, samp_rate, sym_rate, ALPHA, NTAPS)
    rrc_rx_taps = firdes.root_raised_cosine(1, samp_rate, sym_rate, ALPHA, NTAPS)
    rx_noise_gain = float(np.sum(np.array(rrc_rx_taps) ** 2))
    rrc_peak_gain = float(np.convolve(rrc_tx_taps, rrc_rx_taps)[NTAPS - 1])
    return rrc_tx_taps, rrc_rx_taps, rx_noise_gain, rrc_peak_gain


def measure_tx_sample_power(samp_rate=SAMP_RATE_UNCODED, sym_rate=SYM_RATE_UNCODED, num_symbols=10000):
    """Measure steady-state complex sample power after Tx RRC interpolation filter."""
    rng = np.random.default_rng(0)
    chunks = rng.integers(0, 4, num_symbols, dtype=np.uint8)
    rrc_tx_taps = firdes.root_raised_cosine(SPS, samp_rate, sym_rate, ALPHA, NTAPS)

    tb = gr.top_block()
    src = blocks.vector_source_b(chunks.tolist(), False)
    mod = digital.chunks_to_symbols_bc(QPSK_CONST.points(), 1)
    rrc_tx = filter.interp_fir_filter_ccf(SPS, rrc_tx_taps)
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


def decode_viterbi_exact_llr(rx_unnorm, noise_amp, rx_noise_gain, rrc_peak_gain):
    """Soft-decision Viterbi decoding using analytical CSI-weighted LLR metrics."""
    soft = np.empty(2 * len(rx_unnorm), dtype=np.float32)
    soft[0::2] = rx_unnorm.imag
    soft[1::2] = rx_unnorm.real

    amp_sym = np.sqrt(2.0) * rrc_peak_gain
    llr = (4.0 * amp_sym / ((noise_amp ** 2) * rx_noise_gain)) * soft
    # Map LLR in [-10.4, +10.4] across extended_decoder float_to_uchar(scale=48, bias=128)
    soft_scaled = np.clip(llr / 4.0, -2.6, 2.6).astype(np.float32)

    cc_dec = fec.cc_decoder_make(
        FEC_FRAME_SIZE, FEC_K, FEC_RATE, FEC_POLYS, 0, -1, fec.CC_STREAMING, False
    )
    tb = gr.top_block()
    src = blocks.vector_source_f(soft_scaled.tolist(), False)
    dec = fec.extended_decoder(
        cc_dec, threading="none", ann=None, puncpat="11", integration_period=10000
    )
    snk = blocks.vector_sink_b()

    tb.connect(src, dec, snk)
    tb.run()
    return np.array(snk.data(), dtype=np.uint8)


def run_rayleigh_mrc_batch(
    tx_chunks,
    eb_n0_db,
    fdts,
    num_branches,
    p_sig_sample,
    coded,
    batch_idx,
    rrc_tx_taps,
    rrc_rx_taps,
):
    """
    Execute headless GNU Radio Dual-Branch Rayleigh + Dual Rx RRC -> MRC chain:
    Tx RRC -> 2x fading_model + AWGN -> Dual Rx RRC (+ 22-tap CSI delay) -> mrc_combiner.
    """
    eff_bits_per_sym = 1.0 if coded else 2.0
    eb_n0_lin = 10.0 ** (eb_n0_db / 10.0)
    eb_energy = (p_sig_sample * SPS) / eff_bits_per_sym
    noise_amp = float(np.sqrt(eb_energy / eb_n0_lin))

    n_syms = len(tx_chunks)
    n_samps = n_syms * SPS
    csi_delay_taps = (NTAPS - 1) // 2  # 22-sample Rx RRC group delay alignment

    seed1 = 101 + batch_idx * 1000
    seed2 = 202 + batch_idx * 1000
    nseed1 = 1001 + batch_idx * 1000 + int(round(eb_n0_db * 10))
    nseed2 = 2002 + batch_idx * 1000 + int(round(eb_n0_db * 10))

    tb = gr.top_block()
    src = blocks.vector_source_b(tx_chunks.tolist(), False)
    mod = digital.chunks_to_symbols_bc(QPSK_CONST.points(), 1)
    rrc_tx = filter.interp_fir_filter_ccf(SPS, rrc_tx_taps)

    f1 = channels.fading_model(8, fdts, False, 0.0, seed1)
    f2 = channels.fading_model(8, fdts, False, 0.0, seed2)
    f1_csi = channels.fading_model(8, fdts, False, 0.0, seed1)
    f2_csi = channels.fading_model(8, fdts, False, 0.0, seed2)

    csi_ones1 = blocks.vector_source_c([1.0 + 0.0j] * n_samps, False)
    csi_ones2 = blocks.vector_source_c([1.0 + 0.0j] * n_samps, False)

    n1 = analog.noise_source_c(analog.GR_GAUSSIAN, noise_amp, nseed1)
    n2 = analog.noise_source_c(analog.GR_GAUSSIAN, noise_amp, nseed2)
    add1 = blocks.add_vcc(1)
    add2 = blocks.add_vcc(1)

    rrc_rx1 = filter.fir_filter_ccf(1, rrc_rx_taps)
    rrc_rx2 = filter.fir_filter_ccf(1, rrc_rx_taps)
    d_csi1 = blocks.delay(gr.sizeof_gr_complex, csi_delay_taps)
    d_csi2 = blocks.delay(gr.sizeof_gr_complex, csi_delay_taps)

    # Normalized MRC for hard-decision Uncoded QPSK; unnormalized MRC for exact LLR Soft Viterbi
    mrc = mrc_combiner(normalize=(not coded), eps=1e-12, enable_branch2=(num_branches == 2))
    snk = blocks.vector_sink_c()

    tb.connect(src, mod, rrc_tx)
    tb.connect(rrc_tx, f1, (add1, 0))
    tb.connect(n1, (add1, 1))
    tb.connect(rrc_tx, f2, (add2, 0))
    tb.connect(n2, (add2, 1))

    tb.connect(add1, rrc_rx1, (mrc, 0))
    tb.connect(add2, rrc_rx2, (mrc, 1))
    tb.connect(csi_ones1, f1_csi, d_csi1, (mrc, 2))
    tb.connect(csi_ones2, f2_csi, d_csi2, (mrc, 3))
    tb.connect(mrc, snk)
    tb.run()

    # Exact Tx+Rx RRC matched-filter delay is (NTAPS - 1) = 44 samples = 11 symbols
    y_sym = np.array(snk.data())[NTAPS - 1 :: SPS]
    return y_sym, noise_amp


def simulate_batch(
    eb_n0_db,
    fdts,
    num_branches,
    p_sig_sample,
    coded,
    batch_idx,
    rrc_tx_taps,
    rrc_rx_taps,
    rx_noise_gain,
    rrc_peak_gain,
):
    """Run one Monte Carlo batch and return (bit_errors, evaluated_bits)."""
    n_info_bits = 65536  # Multiple of FEC_FRAME_SIZE=4096 (65536 coded syms / 32768 uncoded syms)
    rng_seed = (20000 if coded else 10000) + int(round(eb_n0_db * 100)) + batch_idx * 97
    rng = np.random.default_rng(rng_seed)

    if coded:
        info_bits = rng.integers(0, 2, n_info_bits, dtype=np.uint8)
        coded_bits = encode_convolutional(info_bits)
        tx_chunks = (coded_bits[0::2] << 1) | coded_bits[1::2]
    else:
        n_info_unc = n_info_bits * 2  # 131,072 bits = 65,536 QPSK symbols
        info_bits = rng.integers(0, 2, n_info_unc, dtype=np.uint8)
        tx_chunks = (info_bits[0::2] << 1) | info_bits[1::2]

    y_sym, noise_amp = run_rayleigh_mrc_batch(
        tx_chunks=tx_chunks,
        eb_n0_db=eb_n0_db,
        fdts=fdts,
        num_branches=num_branches,
        p_sig_sample=p_sig_sample,
        coded=coded,
        batch_idx=batch_idx,
        rrc_tx_taps=rrc_tx_taps,
        rrc_rx_taps=rrc_rx_taps,
    )

    if coded:
        dec_bits = decode_viterbi_exact_llr(y_sym, noise_amp, rx_noise_gain, rrc_peak_gain)
        skip_head, skip_tail = 500, 200
        if len(dec_bits) <= skip_head + skip_tail:
            return 0, 0
        n_eval = min(len(dec_bits), len(info_bits)) - skip_head - skip_tail
        tx_eval = info_bits[skip_head : skip_head + n_eval]
        rx_eval = dec_bits[skip_head : skip_head + n_eval]
    else:
        skip_sym = 50
        n_cmp = min(len(y_sym), len(tx_chunks)) - 2 * skip_sym
        if n_cmp <= 0:
            return 0, 0
        y_eval = y_sym[skip_sym : skip_sym + n_cmp]
        rx_eval = np.empty(2 * n_cmp, dtype=np.uint8)
        rx_eval[0::2] = (y_eval.imag > 0).astype(np.uint8)
        rx_eval[1::2] = (y_eval.real > 0).astype(np.uint8)
        tx_eval = info_bits[2 * skip_sym : 2 * (skip_sym + n_cmp)]

    errors = int(np.sum(tx_eval != rx_eval))
    return errors, len(tx_eval)


def measure_ber_point(
    eb_n0_db,
    fdts,
    num_branches,
    p_sig_sample,
    coded,
    rrc_tx_taps,
    rrc_rx_taps,
    rx_noise_gain,
    rrc_peak_gain,
):
    """Adaptive Monte Carlo simulation across independent fading seeds."""
    if fdts <= 1e-4:
        min_batches = 12
        max_batches = 14
    else:
        min_batches = 2
        max_batches = 8 if coded else 10
    target_errors = 150

    total_errors = 0
    total_bits = 0
    batch_idx = 0

    while batch_idx < min_batches or (total_errors < target_errors and batch_idx < max_batches):
        errs, n_eval = simulate_batch(
            eb_n0_db=eb_n0_db,
            fdts=fdts,
            num_branches=num_branches,
            p_sig_sample=p_sig_sample,
            coded=coded,
            batch_idx=batch_idx,
            rrc_tx_taps=rrc_tx_taps,
            rrc_rx_taps=rrc_rx_taps,
            rx_noise_gain=rx_noise_gain,
            rrc_peak_gain=rrc_peak_gain,
        )
        total_errors += errs
        total_bits += n_eval
        batch_idx += 1

    ber = total_errors / total_bits if total_bits > 0 else 0.0
    return ber, total_errors, total_bits


def proakis_rayleigh_mrc_theory(eb_n0_db, num_branches):
    """Exact Proakis & Salehi (5th Ed.) closed-form Rayleigh QPSK BER for L branches."""
    gamma_bar = 10.0 ** (np.asarray(eb_n0_db, dtype=float) / 10.0)
    mu = np.sqrt(gamma_bar / (1.0 + gamma_bar))
    p = 0.5 * (1.0 - mu)
    if num_branches == 1:
        return p
    if num_branches == 2:
        return (p ** 2) * (3.0 - 2.0 * p)
    raise ValueError(f"Unsupported num_branches={num_branches}")


def interpolate_snr_at_ber(snr_db_arr, ber_arr, target_ber=1e-3):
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


def sweep_configuration(
    eb_n0_grid,
    fdts,
    num_branches,
    p_sig_sample,
    coded,
    rrc_tx_taps,
    rrc_rx_taps,
    rx_noise_gain,
    rrc_peak_gain,
    early_stop_min_snr=0.0,
):
    """Sweep Eb/N0 grid for one (mode, fDTs, L) curve with clean zero-error early stop."""
    snrs, bers, errs_list, bits_list = [], [], [], []
    consec_zero = 0

    for snr in eb_n0_grid:
        ber, errs, n_bits = measure_ber_point(
            eb_n0_db=float(snr),
            fdts=fdts,
            num_branches=num_branches,
            p_sig_sample=p_sig_sample,
            coded=coded,
            rrc_tx_taps=rrc_tx_taps,
            rrc_rx_taps=rrc_rx_taps,
            rx_noise_gain=rx_noise_gain,
            rrc_peak_gain=rrc_peak_gain,
        )
        snrs.append(float(snr))
        bers.append(ber)
        errs_list.append(errs)
        bits_list.append(n_bits)

        status = f"Error-free (<{1.0 / n_bits:.1e})" if errs == 0 else "Measured"
        print(
            f"| {fdts:>7.0e} | L={num_branches} | {snr:5.1f} | {n_bits:10,d} | {errs:8,d} | {ber:11.4e} | {status:<21} |"
        )

        if errs == 0 and snr >= early_stop_min_snr:
            consec_zero += 1
        else:
            consec_zero = 0

        if consec_zero >= 2:
            break

    return np.array(snrs), np.array(bers), errs_list, bits_list


def main():
    t_start = time.time()
    print("==========================================================================================")
    print("  PRJ-MCOM GATE-4: MULTI-DOPPLER RAYLEIGH FADING & 2-BRANCH MRC BENCHMARK (GNU RADIO 3.10)")
    print("  Author: Thuy Tien | Mobile Communications (61ECE314, VGU)                               ")
    print("  NOTE: fDTs is normalized per-sample Doppler on channels.fading_model (stress-test grid) ")
    print("==========================================================================================")

    rrc_tx_unc, rrc_rx_unc, rx_ng_unc, rrc_pk_unc = get_rrc_calibration(SAMP_RATE_UNCODED, SYM_RATE_UNCODED)
    rrc_tx_cod, rrc_rx_cod, rx_ng_cod, rrc_pk_cod = get_rrc_calibration(SAMP_RATE_CODED, SYM_RATE_CODED)

    p_sig_unc = measure_tx_sample_power(SAMP_RATE_UNCODED, SYM_RATE_UNCODED)
    p_sig_cod = measure_tx_sample_power(SAMP_RATE_CODED, SYM_RATE_CODED)
    print(f"[INFO] Calibrated Tx RRC sample power: Uncoded={p_sig_unc:.4f}, Coded={p_sig_cod:.4f}")
    print(f"[INFO] Rx RRC matched filter: peak_gain={rrc_pk_unc:.6f}, noise_gain={rx_ng_unc:.6f}")

    eb_n0_uncoded_l1 = np.arange(0, 28, 2, dtype=float)
    eb_n0_uncoded_l2 = np.arange(0, 24, 2, dtype=float)
    eb_n0_coded = np.arange(0, 28, 2, dtype=float)

    unc_results = {}
    cod_results = {}

    print("\n[1/2] Sweeping Uncoded QPSK (Dual Rx RRC -> mrc_combiner, fDTs in {1e-4, 1e-3, 1e-2})...")
    print("------------------------------------------------------------------------------------------")
    print("|  fDTs   | Br  | Eb/N0 | Eval Bits  | Bit Errs | Empirical BER | Status                |")
    print("------------------------------------------------------------------------------------------")
    for fdts in FDTS_LIST:
        for num_br in [1, 2]:
            unc_results[(fdts, num_br)] = sweep_configuration(
                eb_n0_grid=eb_n0_uncoded_l1 if num_br == 1 else eb_n0_uncoded_l2,
                fdts=fdts,
                num_branches=num_br,
                p_sig_sample=p_sig_unc,
                coded=False,
                rrc_tx_taps=rrc_tx_unc,
                rrc_rx_taps=rrc_rx_unc,
                rx_noise_gain=rx_ng_unc,
                rrc_peak_gain=rrc_pk_unc,
                early_stop_min_snr=20.0 if num_br == 2 else 999.0,
            )
    print("------------------------------------------------------------------------------------------")

    print("\n[2/2] Sweeping Coded QPSK FEC (K=7, R=1/2 Soft Viterbi + Dual Rx RRC -> MRC)...")
    print("------------------------------------------------------------------------------------------")
    print("|  fDTs   | Br  | Eb/N0 | Eval Bits  | Bit Errs |   Coded BER   | Status                |")
    print("------------------------------------------------------------------------------------------")
    for fdts in FDTS_LIST:
        for num_br in [1, 2]:
            cod_results[(fdts, num_br)] = sweep_configuration(
                eb_n0_grid=eb_n0_coded,
                fdts=fdts,
                num_branches=num_br,
                p_sig_sample=p_sig_cod,
                coded=True,
                rrc_tx_taps=rrc_tx_cod,
                rrc_rx_taps=rrc_rx_cod,
                rx_noise_gain=rx_ng_cod,
                rrc_peak_gain=rrc_pk_cod,
                early_stop_min_snr=0.0,
            )
    print("------------------------------------------------------------------------------------------")

    # Theoretical Proakis crossover at BER = 1e-3
    theory_fine_snr = np.linspace(0, 26.5, 500)
    th_l1_1e3 = interpolate_snr_at_ber(theory_fine_snr, proakis_rayleigh_mrc_theory(theory_fine_snr, 1), 1e-3)
    th_l2_1e3 = interpolate_snr_at_ber(theory_fine_snr, proakis_rayleigh_mrc_theory(theory_fine_snr, 2), 1e-3)
    th_gain_1e3 = th_l1_1e3 - th_l2_1e3

    print("\n=== QUANTITATIVE ACCEPTANCE CRITERIA (MCOM-06 / CRITERION A3 @ BER = 1e-3) ===")
    print(f"Proakis Theory Uncoded Rayleigh @ BER=1e-3: L=1 = {th_l1_1e3:.2f} dB | L=2 MRC = {th_l2_1e3:.2f} dB | Gain = {th_gain_1e3:.2f} dB")

    unc_gains = {}
    cod_gains = {}
    for fdts in FDTS_LIST:
        s1, b1, _, _ = unc_results[(fdts, 1)]
        s2, b2, _, _ = unc_results[(fdts, 2)]
        u_l1 = interpolate_snr_at_ber(s1, b1, 1e-3)
        u_l2 = interpolate_snr_at_ber(s2, b2, 1e-3)
        u_gain = (u_l1 - u_l2) if (u_l1 is not None and u_l2 is not None) else None
        unc_gains[fdts] = (u_l1, u_l2, u_gain)

        c_s1, c_b1, _, _ = cod_results[(fdts, 1)]
        c_s2, c_b2, _, _ = cod_results[(fdts, 2)]
        c_l1 = interpolate_snr_at_ber(c_s1, c_b1, 1e-3)
        c_l2 = interpolate_snr_at_ber(c_s2, c_b2, 1e-3)
        c_gain = (c_l1 - c_l2) if (c_l1 is not None and c_l2 is not None) else None
        cod_gains[fdts] = (c_l1, c_l2, c_gain)

        u_status = "PASS" if (u_gain is not None and u_gain >= 3.0) else "FAIL"
        c_status = "PASS" if (c_gain is not None and c_gain >= 3.0) else "FAIL"
        u_l1_str = f"{u_l1:.2f} dB" if u_l1 is not None else "N/A"
        u_l2_str = f"{u_l2:.2f} dB" if u_l2 is not None else "N/A"
        u_g_str = f"{u_gain:.2f} dB" if u_gain is not None else "N/A"
        c_l1_str = f"{c_l1:.2f} dB" if c_l1 is not None else "N/A"
        c_l2_str = f"{c_l2:.2f} dB" if c_l2 is not None else "N/A"
        c_g_str = f"{c_gain:.2f} dB" if c_gain is not None else "N/A"

        print(
            f"  fDTs={fdts:g} | Uncoded: L=1 {u_l1_str}, L=2 {u_l2_str}, Gain={u_g_str} [{u_status}]"
            f" || Coded: L=1 {c_l1_str}, L=2 {c_l2_str}, Gain={c_g_str} [{c_status}]"
        )
        assert u_gain is not None and u_gain >= 3.0, f"Criterion A3 failed (Uncoded, fDTs={fdts})"
        assert c_gain is not None and c_gain >= 3.0, f"Criterion A3 failed (Coded, fDTs={fdts})"

    # Generate 2-panel IEEE publication-ready comparison figure
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.2, 6.2), sharey=True)

    snr_grid_th = np.linspace(0.0, 26.5, 300)
    awgn_th = 0.5 * sp.erfc(np.sqrt(10.0 ** (snr_grid_th / 10.0)))
    ray_l1_th = proakis_rayleigh_mrc_theory(snr_grid_th, 1)
    ray_l2_th = proakis_rayleigh_mrc_theory(snr_grid_th, 2)

    l1_styles = {
        1e-4: ("#c0392b", "o", r"$L=1$, $f_D T_s = 10^{-4}$"),
        1e-3: ("#e67e22", "s", r"$L=1$, $f_D T_s = 10^{-3}$"),
        1e-2: ("#d35400", "^", r"$L=1$, $f_D T_s = 10^{-2}$"),
    }
    l2_styles = {
        1e-4: ("#1f77b4", "o", r"$L=2$ MRC, $f_D T_s = 10^{-4}$"),
        1e-3: ("#17becf", "s", r"$L=2$ MRC, $f_D T_s = 10^{-3}$"),
        1e-2: ("#0b3c5d", "^", r"$L=2$ MRC, $f_D T_s = 10^{-2}$"),
    }

    # Panel (a): Uncoded QPSK
    ax1.semilogy(snr_grid_th, awgn_th, color="0.65", linestyle=":", linewidth=1.4, label="Theory AWGN QPSK")
    ax1.semilogy(snr_grid_th, ray_l1_th, "k--", linewidth=1.6, label=r"Theory Rayleigh $L=1$")
    ax1.semilogy(snr_grid_th, ray_l2_th, "k-.", linewidth=1.6, label=r"Theory Rayleigh $L=2$ MRC")

    for fdts in FDTS_LIST:
        s1, b1, _, _ = unc_results[(fdts, 1)]
        m1 = b1 > 0
        c1, mk1, lb1 = l1_styles[fdts]
        ax1.semilogy(s1[m1], b1[m1], color=c1, marker=mk1, linestyle="-", linewidth=1.5, markersize=5.2, label=lb1)

        s2, b2, _, _ = unc_results[(fdts, 2)]
        m2 = b2 > 0
        c2, mk2, lb2 = l2_styles[fdts]
        ax1.semilogy(s2[m2], b2[m2], color=c2, marker=mk2, linestyle="-", linewidth=1.7, markersize=5.2, label=lb2)

    ax1.axhline(1e-3, color="gray", linestyle=":", linewidth=1.2)

    ax1.set_title("(a) Uncoded QPSK (Dual Rx RRC $\\rightarrow$ MRC)", fontsize=11.5, fontweight="bold")
    ax1.set_xlabel(r"$E_b/N_0$ (dB)", fontsize=11)
    ax1.set_ylabel("Bit Error Rate (BER)", fontsize=11)
    ax1.set_xlim([-0.5, 26.5])
    ax1.set_ylim([1e-5, 1.0])
    ax1.grid(True, which="both", linestyle="--", alpha=0.5)
    ax1.legend(fontsize=8.0, loc="lower left", ncol=1, framealpha=0.92)

    # Panel (b): Coded QPSK FEC (K=7, R=1/2)
    ax2.semilogy(snr_grid_th, ray_l1_th, color="0.72", linestyle="--", linewidth=1.3, label=r"Ref: Uncoded Rayleigh $L=1$")
    ax2.semilogy(snr_grid_th, ray_l2_th, color="0.60", linestyle="-.", linewidth=1.3, label=r"Ref: Uncoded Rayleigh $L=2$")

    for fdts in FDTS_LIST:
        s1, b1, _, _ = cod_results[(fdts, 1)]
        m1 = b1 > 0
        c1, mk1, lb1 = l1_styles[fdts]
        ax2.semilogy(s1[m1], b1[m1], color=c1, marker=mk1, linestyle="-", linewidth=1.5, markersize=5.2, label="Coded " + lb1)

        s2, b2, _, _ = cod_results[(fdts, 2)]
        m2 = b2 > 0
        c2, mk2, lb2 = l2_styles[fdts]
        ax2.semilogy(s2[m2], b2[m2], color=c2, marker=mk2, linestyle="-", linewidth=1.7, markersize=5.2, label="Coded " + lb2)

    ax2.axhline(1e-3, color="gray", linestyle=":", linewidth=1.2)

    ax2.set_title(r"(b) Coded QPSK ($K=7, R=1/2$ Soft Viterbi + MRC)", fontsize=11.5, fontweight="bold")
    ax2.set_xlabel(r"$E_b/N_0$ (dB)", fontsize=11)
    ax2.set_xlim([-0.5, 26.5])
    ax2.set_ylim([1e-5, 1.0])
    ax2.grid(True, which="both", linestyle="--", alpha=0.5)
    ax2.legend(fontsize=8.0, loc="lower left", ncol=1, framealpha=0.92)

    fig.suptitle(
        "PRJ-MCOM GATE-4: Multi-Doppler Rayleigh Fading & 2-Branch MRC Benchmark (GNU Radio 3.10)",
        fontsize=13,
        fontweight="bold",
    )
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig("rayleigh_mrc_doppler_comparison.png", dpi=300)
    plt.savefig("rayleigh_mrc_doppler_comparison.pdf")
    plt.close(fig)

    elapsed = time.time() - t_start
    print(f"\n[SUCCESS] Saved rayleigh_mrc_doppler_comparison.png and .pdf in {elapsed:.1f}s.")


if __name__ == "__main__":
    main()
