import numpy as np
from gnuradio import gr


class blk(gr.sync_block):
    def __init__(self, normalize=True, eps=0.05, enable_branch2=True, noise_amp=0.08, clip_mag=3.0):
        gr.sync_block.__init__(
            self,
            name='MRC Combiner (2-Branch MMSE)',
            in_sig=[np.complex64, np.complex64, np.complex64, np.complex64],
            out_sig=[np.complex64, np.float32],
        )
        self.normalize = bool(normalize)
        self.eps = float(eps)
        self.enable_branch2 = bool(enable_branch2)
        self.noise_amp = float(noise_amp)
        self.clip_mag = float(clip_mag)

    def work(self, input_items, output_items):
        r1, r2, h1, h2 = input_items[0], input_items[1], input_items[2], input_items[3]
        out = output_items[0]
        snr_out = output_items[1]
        if len(out) == 0:
            return 0
        p1 = h1.real * h1.real + h1.imag * h1.imag
        if self.enable_branch2:
            p2 = h2.real * h2.real + h2.imag * h2.imag
            g_eff = p1 + p2
            combined = np.conj(h1) * r1 + np.conj(h2) * r2
        else:
            g_eff = p1
            combined = np.conj(h1) * r1
        noise_var_rx = max(0.25 * self.noise_amp * self.noise_amp, 1e-6)
        if self.normalize:
            reg = max(self.eps, noise_var_rx)
            combined = combined / (g_eff + reg)
        if self.clip_mag > 0.0:
            mag = np.abs(combined)
            mask = mag > self.clip_mag
            if np.any(mask):
                combined[mask] *= (self.clip_mag / mag[mask])
        out[:] = combined.astype(np.complex64)
        snr_db = 10.0 * np.log10(np.maximum(g_eff / noise_var_rx, 1e-3))
        snr_out[:] = snr_db.astype(np.float32)
        return len(out)
