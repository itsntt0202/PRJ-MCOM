"""
Custom Maximal Ratio Combining (MRC) Sync Block for GNU Radio 3.10
Project: PRJ-MCOM (Mobile Communications - 61ECE314, VGU Sem5)
Task: MCOM-05 (GATE-4 Deliverable)

Implements 2-branch Genie-Aided MRC diversity combining:
    y[n] = (conj(h1[n]) * r1[n] + conj(h2[n]) * r2[n]) / (|h1[n]|^2 + |h2[n]|^2 + eps)
"""

import numpy as np
from gnuradio import gr


class mrc_combiner(gr.sync_block):
    """
    2-Branch Genie-Aided Maximal Ratio Combining (MRC) GNU Radio Sync Block.

    Inputs (np.complex64):
        in[0]: r1 - Branch 1 received complex signal (h1 * s + n1)
        in[1]: r2 - Branch 2 received complex signal (h2 * s + n2)
        in[2]: h1 - Branch 1 complex channel fading coefficient
        in[3]: h2 - Branch 2 complex channel fading coefficient

    Output (np.complex64):
        out[0]: y - Diversity-combined complex signal
    """

    def __init__(self, normalize=True, eps=1e-12, enable_branch2=True):
        gr.sync_block.__init__(
            self,
            name="MRC Combiner (2-Branch)",
            in_sig=[np.complex64, np.complex64, np.complex64, np.complex64],
            out_sig=[np.complex64],
        )
        self.normalize = bool(normalize)
        self.eps = float(eps)
        self.enable_branch2 = bool(enable_branch2)

    def work(self, input_items, output_items):
        r1 = input_items[0]
        r2 = input_items[1]
        h1 = input_items[2]
        h2 = input_items[3]
        out = output_items[0]

        n_samples = len(out)
        if n_samples == 0:
            return 0

        if self.enable_branch2:
            combined = np.conj(h1) * r1 + np.conj(h2) * r2
            if self.normalize:
                power_sum = (
                    (h1.real * h1.real + h1.imag * h1.imag)
                    + (h2.real * h2.real + h2.imag * h2.imag)
                    + self.eps
                )
                combined = combined / power_sum
        else:
            # Single-branch coherent reference mode (L = 1)
            combined = np.conj(h1) * r1
            if self.normalize:
                power_sum = (h1.real * h1.real + h1.imag * h1.imag) + self.eps
                combined = combined / power_sum

        out[:] = combined.astype(np.complex64)
        return n_samples


def _run_unit_tests():
    """Verify MRC combining math, deep-fade resilience, and SNR gain in GNU Radio."""
    from gnuradio import blocks

    print("======================================================================")
    print("  PRJ-MCOM MCOM-05: MRC DIVERSITY BLOCK UNIT TESTS")
    print("======================================================================")

    # Test 1: Noiseless co-phasing and exact QPSK symbol recovery
    rng = np.random.default_rng(42)
    n_syms = 4096
    qpsk_pts = np.array([-1 - 1j, -1 + 1j, 1 + 1j, 1 - 1j], dtype=np.complex64) / np.sqrt(2.0)
    s = qpsk_pts[rng.integers(0, 4, n_syms)]

    h1 = ((rng.standard_normal(n_syms) + 1j * rng.standard_normal(n_syms)) / np.sqrt(2.0)).astype(np.complex64)
    h2 = ((rng.standard_normal(n_syms) + 1j * rng.standard_normal(n_syms)) / np.sqrt(2.0)).astype(np.complex64)
    # Inject a total deep fade on branch 1 for the first 64 samples to test NaN safety
    h1[:64] = 0.0 + 0.0j

    r1 = (h1 * s).astype(np.complex64)
    r2 = (h2 * s).astype(np.complex64)

    tb = gr.top_block()
    mrc = mrc_combiner(normalize=True, eps=1e-12, enable_branch2=True)
    snk = blocks.vector_sink_c()
    tb.connect(blocks.vector_source_c(r1.tolist(), False), (mrc, 0))
    tb.connect(blocks.vector_source_c(r2.tolist(), False), (mrc, 1))
    tb.connect(blocks.vector_source_c(h1.tolist(), False), (mrc, 2))
    tb.connect(blocks.vector_source_c(h2.tolist(), False), (mrc, 3))
    tb.connect(mrc, snk)
    tb.run()

    y_out = np.array(snk.data(), dtype=np.complex64)
    assert not np.any(np.isnan(y_out)), "NaN detected in MRC output"
    max_err = float(np.max(np.abs(y_out - s)))
    print(f"[PASS] Test 1 (Noiseless recovery & zero-fade safety): max |y - s| = {max_err:.3e}")
    assert max_err < 1e-5

    # Test 2: Noisy Rayleigh SNR gain (L=2 MRC vs L=1 single branch)
    noise_std = 0.25
    n1 = noise_std * (rng.standard_normal(n_syms) + 1j * rng.standard_normal(n_syms)) / np.sqrt(2.0)
    n2 = noise_std * (rng.standard_normal(n_syms) + 1j * rng.standard_normal(n_syms)) / np.sqrt(2.0)
    r1_n = (h1 * s + n1).astype(np.complex64)
    r2_n = (h2 * s + n2).astype(np.complex64)

    def run_mode(enable_b2):
        t = gr.top_block()
        m = mrc_combiner(normalize=True, eps=1e-12, enable_branch2=enable_b2)
        sk = blocks.vector_sink_c()
        t.connect(blocks.vector_source_c(r1_n.tolist(), False), (m, 0))
        t.connect(blocks.vector_source_c(r2_n.tolist(), False), (m, 1))
        t.connect(blocks.vector_source_c(h1.tolist(), False), (m, 2))
        t.connect(blocks.vector_source_c(h2.tolist(), False), (m, 3))
        t.connect(m, sk)
        t.run()
        return np.array(sk.data(), dtype=np.complex64)

    y_1br = run_mode(False)
    y_2br = run_mode(True)

    # Compare symbol error rate (excluding first 64 zeroed-h1 samples for fair L=1 vs L=2 check)
    ser_1br = float(np.mean((np.sign(y_1br[64:].real) != np.sign(s[64:].real)) | (np.sign(y_1br[64:].imag) != np.sign(s[64:].imag))))
    ser_2br = float(np.mean((np.sign(y_2br[64:].real) != np.sign(s[64:].real)) | (np.sign(y_2br[64:].imag) != np.sign(s[64:].imag))))
    print(f"[PASS] Test 2 (Rayleigh SER @ sigma={noise_std}): L=1 SER = {ser_1br:.5f}, L=2 MRC SER = {ser_2br:.5f}")
    assert ser_2br < ser_1br

    print("[SUCCESS] All mrc_diversity_block unit tests passed.")


if __name__ == "__main__":
    _run_unit_tests()
