import numpy as np
from gnuradio import gr


class blk(gr.sync_block):
    def __init__(self, normalize=True, eps=1e-12, enable_branch2=True):
        gr.sync_block.__init__(
            self,
            name='MRC Combiner (2-Branch)',
            in_sig=[np.complex64, np.complex64, np.complex64, np.complex64],
            out_sig=[np.complex64],
        )
        self.normalize = bool(normalize)
        self.eps = float(eps)
        self.enable_branch2 = bool(enable_branch2)

    def work(self, input_items, output_items):
        r1, r2, h1, h2 = input_items[0], input_items[1], input_items[2], input_items[3]
        out = output_items[0]
        if len(out) == 0:
            return 0
        if self.enable_branch2:
            combined = np.conj(h1) * r1 + np.conj(h2) * r2
            if self.normalize:
                power_sum = (h1.real * h1.real + h1.imag * h1.imag) + (h2.real * h2.real + h2.imag * h2.imag) + self.eps
                combined = combined / power_sum
        else:
            combined = np.conj(h1) * r1
            if self.normalize:
                power_sum = (h1.real * h1.real + h1.imag * h1.imag) + self.eps
                combined = combined / power_sum
        out[:] = combined.astype(np.complex64)
        return len(out)
