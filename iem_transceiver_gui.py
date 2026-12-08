#!/usr/bin/env python3
# -*- coding: utf-8 -*-

#
# SPDX-License-Identifier: GPL-3.0
#
# GNU Radio Python Flow Graph
# Title: PRJ-MCOM MCOM-08: Live Wireless IEM Transceiver Dashboard (MRC + Ts/2 LMS)
# Author: Thuy Tien & Quang Thien (built on MCOM-07 by Van Phuong)
# Description: Interactive real-time GNU Radio QT GUI dashboard with live MMSE-regularized MRC diversity toggle, Ts/2 LMS equalizer bypass, AWGN/ISI sliders, 200-packet PLR monitor, and instantaneous Post-MRC SNR gauge
# GNU Radio version: 3.10.12.0

from PyQt5 import Qt
from gnuradio import qtgui
from PyQt5 import QtCore
from gnuradio import analog
from gnuradio import blocks
from gnuradio import channels
from gnuradio import digital
from gnuradio import filter
from gnuradio.filter import firdes
from gnuradio import gr
from gnuradio.fft import window
import sys
import signal
from PyQt5 import Qt
from argparse import ArgumentParser
from gnuradio.eng_arg import eng_float, intx
from gnuradio import eng_notation
import iem_transceiver_gui_epy_block_depacketizer as epy_block_depacketizer  # embedded python block
import iem_transceiver_gui_epy_block_mrc as epy_block_mrc  # embedded python block
import iem_transceiver_gui_epy_block_packetizer as epy_block_packetizer  # embedded python block
import numpy as np
import sip
import threading


def snipfcn_snippet_costas_bounds(self):
    self.digital_costas_loop_cc_0.set_max_freq(0.05)
    self.digital_costas_loop_cc_0.set_min_freq(-0.05)


def snippets_main_after_init(tb):
    snipfcn_snippet_costas_bounds(tb)

class iem_transceiver_gui(gr.top_block, Qt.QWidget):

    def __init__(self):
        gr.top_block.__init__(self, "PRJ-MCOM MCOM-08: Live Wireless IEM Transceiver Dashboard (MRC + Ts/2 LMS)", catch_exceptions=True)
        Qt.QWidget.__init__(self)
        self.setWindowTitle("PRJ-MCOM MCOM-08: Live Wireless IEM Transceiver Dashboard (MRC + Ts/2 LMS)")
        qtgui.util.check_set_qss()
        try:
            self.setWindowIcon(Qt.QIcon.fromTheme('gnuradio-grc'))
        except BaseException as exc:
            print(f"Qt GUI: Could not set Icon: {str(exc)}", file=sys.stderr)
        self.top_scroll_layout = Qt.QVBoxLayout()
        self.setLayout(self.top_scroll_layout)
        self.top_scroll = Qt.QScrollArea()
        self.top_scroll.setFrameStyle(Qt.QFrame.NoFrame)
        self.top_scroll_layout.addWidget(self.top_scroll)
        self.top_scroll.setWidgetResizable(True)
        self.top_widget = Qt.QWidget()
        self.top_scroll.setWidget(self.top_widget)
        self.top_layout = Qt.QVBoxLayout(self.top_widget)
        self.top_grid_layout = Qt.QGridLayout()
        self.top_layout.addLayout(self.top_grid_layout)

        self.settings = Qt.QSettings("gnuradio/flowgraphs", "iem_transceiver_gui")

        try:
            geometry = self.settings.value("geometry")
            if geometry:
                self.restoreGeometry(geometry)
        except BaseException as exc:
            print(f"Qt GUI: Could not restore geometry: {str(exc)}", file=sys.stderr)
        self.flowgraph_started = threading.Event()

        ##################################################
        # Variables
        ##################################################
        self.sym_rate = sym_rate = 416000
        self.sps = sps = 4
        self.samp_rate = samp_rate = 1664000
        self.qpsk_const = qpsk_const = digital.constellation_qpsk().base()
        self.qpsk_const.set_npwr(1.0)
        self.ntaps = ntaps = 45
        self.noise_amp = noise_amp = 0.08
        self.lms_mu = lms_mu = 0.005
        self.isi_gain = isi_gain = 0.5
        self.fDTs = fDTs = 0.001
        self.eq_taps = eq_taps = 15
        self.enable_lms = enable_lms = 1
        self.enable_branch2 = enable_branch2 = True
        self.audio_rate = audio_rate = 48000
        self.alpha = alpha = 0.35

        ##################################################
        # Blocks
        ##################################################

        self._noise_amp_range = qtgui.Range(0.0, 0.35, 0.01, 0.08, 200)
        self._noise_amp_win = qtgui.RangeWidget(self._noise_amp_range, self.set_noise_amp, "AWGN Noise Amplitude", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_grid_layout.addWidget(self._noise_amp_win, 1, 0, 1, 2)
        for r in range(1, 2):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(0, 2):
            self.top_grid_layout.setColumnStretch(c, 1)
        self._isi_gain_range = qtgui.Range(0.0, 0.8, 0.05, 0.5, 200)
        self._isi_gain_win = qtgui.RangeWidget(self._isi_gain_range, self.set_isi_gain, "Multipath ISI Echo Gain (tau=1.5 Ts)", "counter_slider", float, QtCore.Qt.Horizontal)
        self.top_grid_layout.addWidget(self._isi_gain_win, 1, 2, 1, 2)
        for r in range(1, 2):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(2, 4):
            self.top_grid_layout.setColumnStretch(c, 1)
        _enable_lms_check_box = Qt.QCheckBox("Enable 15-Tap Ts/2 LMS Equalizer")
        self._enable_lms_choices = {True: 1, False: 0}
        self._enable_lms_choices_inv = dict((v,k) for k,v in self._enable_lms_choices.items())
        self._enable_lms_callback = lambda i: Qt.QMetaObject.invokeMethod(_enable_lms_check_box, "setChecked", Qt.Q_ARG("bool", self._enable_lms_choices_inv[i]))
        self._enable_lms_callback(self.enable_lms)
        _enable_lms_check_box.stateChanged.connect(lambda i: self.set_enable_lms(self._enable_lms_choices[bool(i)]))
        self.top_grid_layout.addWidget(_enable_lms_check_box, 0, 1, 1, 1)
        for r in range(0, 1):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(1, 2):
            self.top_grid_layout.setColumnStretch(c, 1)
        _enable_branch2_check_box = Qt.QCheckBox("Enable 2-Branch MRC Diversity")
        self._enable_branch2_choices = {True: True, False: False}
        self._enable_branch2_choices_inv = dict((v,k) for k,v in self._enable_branch2_choices.items())
        self._enable_branch2_callback = lambda i: Qt.QMetaObject.invokeMethod(_enable_branch2_check_box, "setChecked", Qt.Q_ARG("bool", self._enable_branch2_choices_inv[i]))
        self._enable_branch2_callback(self.enable_branch2)
        _enable_branch2_check_box.stateChanged.connect(lambda i: self.set_enable_branch2(self._enable_branch2_choices[bool(i)]))
        self.top_grid_layout.addWidget(_enable_branch2_check_box, 0, 0, 1, 1)
        for r in range(0, 1):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(0, 1):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.root_raised_cosine_filter_rx2 = filter.interp_fir_filter_ccf(
            1,
            firdes.root_raised_cosine(
                1,
                samp_rate,
                sym_rate,
                alpha,
                ntaps))
        self.root_raised_cosine_filter_rx1 = filter.interp_fir_filter_ccf(
            1,
            firdes.root_raised_cosine(
                1,
                samp_rate,
                sym_rate,
                alpha,
                ntaps))
        self.root_raised_cosine_filter_0 = filter.interp_fir_filter_ccf(
            sps,
            firdes.root_raised_cosine(
                sps,
                samp_rate,
                sym_rate,
                alpha,
                ntaps))
        self.qtgui_time_sink_x_0 = qtgui.time_sink_f(
            1024, #size
            audio_rate, #samp_rate
            "Recovered 48 kHz PCM Audio Waveform", #name
            1, #number of inputs
            None # parent
        )
        self.qtgui_time_sink_x_0.set_update_time(0.10)
        self.qtgui_time_sink_x_0.set_y_axis(-1, 1)

        self.qtgui_time_sink_x_0.set_y_label('Amplitude', "")

        self.qtgui_time_sink_x_0.enable_tags(True)
        self.qtgui_time_sink_x_0.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, 0, "")
        self.qtgui_time_sink_x_0.enable_autoscale(False)
        self.qtgui_time_sink_x_0.enable_grid(True)
        self.qtgui_time_sink_x_0.enable_axis_labels(True)
        self.qtgui_time_sink_x_0.enable_control_panel(False)
        self.qtgui_time_sink_x_0.enable_stem_plot(False)


        labels = ['Recovered PCM Audio', 'Signal 2', 'Signal 3', 'Signal 4', 'Signal 5',
            'Signal 6', 'Signal 7', 'Signal 8', 'Signal 9', 'Signal 10']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ['blue', 'red', 'green', 'black', 'cyan',
            'magenta', 'yellow', 'dark red', 'dark green', 'dark blue']
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]
        styles = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        markers = [-1, -1, -1, -1, -1,
            -1, -1, -1, -1, -1]


        for i in range(1):
            if len(labels[i]) == 0:
                self.qtgui_time_sink_x_0.set_line_label(i, "Data {0}".format(i))
            else:
                self.qtgui_time_sink_x_0.set_line_label(i, labels[i])
            self.qtgui_time_sink_x_0.set_line_width(i, widths[i])
            self.qtgui_time_sink_x_0.set_line_color(i, colors[i])
            self.qtgui_time_sink_x_0.set_line_style(i, styles[i])
            self.qtgui_time_sink_x_0.set_line_marker(i, markers[i])
            self.qtgui_time_sink_x_0.set_line_alpha(i, alphas[i])

        self._qtgui_time_sink_x_0_win = sip.wrapinstance(self.qtgui_time_sink_x_0.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._qtgui_time_sink_x_0_win, 4, 2, 2, 2)
        for r in range(4, 6):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(2, 4):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.qtgui_number_sink_snr = qtgui.number_sink(
            gr.sizeof_float,
            0,
            qtgui.NUM_GRAPH_HORIZ,
            1,
            None # parent
        )
        self.qtgui_number_sink_snr.set_update_time(0.10)
        self.qtgui_number_sink_snr.set_title("Instantaneous Post-MRC SNR")

        labels = ['Rx SNR', '', '', '', '',
            '', '', '', '', '']
        units = ['dB', '', '', '', '',
            '', '', '', '', '']
        colors = [("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"),
            ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black")]
        factor = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]

        for i in range(1):
            self.qtgui_number_sink_snr.set_min(i, -10)
            self.qtgui_number_sink_snr.set_max(i, 40)
            self.qtgui_number_sink_snr.set_color(i, colors[i][0], colors[i][1])
            if len(labels[i]) == 0:
                self.qtgui_number_sink_snr.set_label(i, "Data {0}".format(i))
            else:
                self.qtgui_number_sink_snr.set_label(i, labels[i])
            self.qtgui_number_sink_snr.set_unit(i, units[i])
            self.qtgui_number_sink_snr.set_factor(i, factor[i])

        self.qtgui_number_sink_snr.enable_autoscale(False)
        self._qtgui_number_sink_snr_win = sip.wrapinstance(self.qtgui_number_sink_snr.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._qtgui_number_sink_snr_win, 0, 3, 1, 1)
        for r in range(0, 1):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(3, 4):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.qtgui_number_sink_plr = qtgui.number_sink(
            gr.sizeof_float,
            0,
            qtgui.NUM_GRAPH_HORIZ,
            1,
            None # parent
        )
        self.qtgui_number_sink_plr.set_update_time(0.10)
        self.qtgui_number_sink_plr.set_title("Live Packet Loss Rate (200-pkt)")

        labels = ['PLR', '', '', '', '',
            '', '', '', '', '']
        units = ['%', '', '', '', '',
            '', '', '', '', '']
        colors = [("blue", "red"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"),
            ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black"), ("black", "black")]
        factor = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]

        for i in range(1):
            self.qtgui_number_sink_plr.set_min(i, 0)
            self.qtgui_number_sink_plr.set_max(i, 100)
            self.qtgui_number_sink_plr.set_color(i, colors[i][0], colors[i][1])
            if len(labels[i]) == 0:
                self.qtgui_number_sink_plr.set_label(i, "Data {0}".format(i))
            else:
                self.qtgui_number_sink_plr.set_label(i, labels[i])
            self.qtgui_number_sink_plr.set_unit(i, units[i])
            self.qtgui_number_sink_plr.set_factor(i, factor[i])

        self.qtgui_number_sink_plr.enable_autoscale(False)
        self._qtgui_number_sink_plr_win = sip.wrapinstance(self.qtgui_number_sink_plr.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._qtgui_number_sink_plr_win, 0, 2, 1, 1)
        for r in range(0, 1):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(2, 3):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.qtgui_freq_sink_x_0 = qtgui.freq_sink_c(
            1024, #size
            window.WIN_BLACKMAN_hARRIS, #wintype
            0, #fc
            samp_rate, #bw
            "Tx vs. Post-MRC Rx Spectrum", #name
            2,
            None # parent
        )
        self.qtgui_freq_sink_x_0.set_update_time(0.10)
        self.qtgui_freq_sink_x_0.set_y_axis((-140), 10)
        self.qtgui_freq_sink_x_0.set_y_label('Relative Gain', 'dB')
        self.qtgui_freq_sink_x_0.set_trigger_mode(qtgui.TRIG_MODE_FREE, 0.0, 0, "")
        self.qtgui_freq_sink_x_0.enable_autoscale(False)
        self.qtgui_freq_sink_x_0.enable_grid(True)
        self.qtgui_freq_sink_x_0.set_fft_average(1.0)
        self.qtgui_freq_sink_x_0.enable_axis_labels(True)
        self.qtgui_freq_sink_x_0.enable_control_panel(False)
        self.qtgui_freq_sink_x_0.set_fft_window_normalized(False)



        labels = ['Tx Spectrum', 'Post-MRC Rx Spectrum', '', '', '',
            '', '', '', '', '']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ["blue", "red", "green", "black", "cyan",
            "magenta", "yellow", "dark red", "dark green", "dark blue"]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(2):
            if len(labels[i]) == 0:
                self.qtgui_freq_sink_x_0.set_line_label(i, "Data {0}".format(i))
            else:
                self.qtgui_freq_sink_x_0.set_line_label(i, labels[i])
            self.qtgui_freq_sink_x_0.set_line_width(i, widths[i])
            self.qtgui_freq_sink_x_0.set_line_color(i, colors[i])
            self.qtgui_freq_sink_x_0.set_line_alpha(i, alphas[i])

        self._qtgui_freq_sink_x_0_win = sip.wrapinstance(self.qtgui_freq_sink_x_0.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._qtgui_freq_sink_x_0_win, 4, 0, 2, 2)
        for r in range(4, 6):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(0, 2):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.qtgui_const_sink_x_0 = qtgui.const_sink_c(
            1024, #size
            "Active Rx QPSK (Toggle MRC / LMS Above)", #name
            1, #number of inputs
            None # parent
        )
        self.qtgui_const_sink_x_0.set_update_time(0.10)
        self.qtgui_const_sink_x_0.set_y_axis((-2), 2)
        self.qtgui_const_sink_x_0.set_x_axis((-2), 2)
        self.qtgui_const_sink_x_0.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, "")
        self.qtgui_const_sink_x_0.enable_autoscale(False)
        self.qtgui_const_sink_x_0.enable_grid(True)
        self.qtgui_const_sink_x_0.enable_axis_labels(True)


        labels = ['Active Rx QPSK', '', '', '', '',
            '', '', '', '', '']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ["blue", "red", "green", "black", "cyan",
            "magenta", "yellow", "dark red", "dark green", "dark blue"]
        styles = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        markers = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(1):
            if len(labels[i]) == 0:
                self.qtgui_const_sink_x_0.set_line_label(i, "Data {0}".format(i))
            else:
                self.qtgui_const_sink_x_0.set_line_label(i, labels[i])
            self.qtgui_const_sink_x_0.set_line_width(i, widths[i])
            self.qtgui_const_sink_x_0.set_line_color(i, colors[i])
            self.qtgui_const_sink_x_0.set_line_style(i, styles[i])
            self.qtgui_const_sink_x_0.set_line_marker(i, markers[i])
            self.qtgui_const_sink_x_0.set_line_alpha(i, alphas[i])

        self._qtgui_const_sink_x_0_win = sip.wrapinstance(self.qtgui_const_sink_x_0.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._qtgui_const_sink_x_0_win, 2, 2, 2, 2)
        for r in range(2, 4):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(2, 4):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.qtgui_const_sink_pre_eq = qtgui.const_sink_c(
            1024, #size
            "Pre-EQ Distorted QPSK (Multipath ISI)", #name
            1, #number of inputs
            None # parent
        )
        self.qtgui_const_sink_pre_eq.set_update_time(0.10)
        self.qtgui_const_sink_pre_eq.set_y_axis((-2), 2)
        self.qtgui_const_sink_pre_eq.set_x_axis((-2), 2)
        self.qtgui_const_sink_pre_eq.set_trigger_mode(qtgui.TRIG_MODE_FREE, qtgui.TRIG_SLOPE_POS, 0.0, 0, "")
        self.qtgui_const_sink_pre_eq.enable_autoscale(False)
        self.qtgui_const_sink_pre_eq.enable_grid(True)
        self.qtgui_const_sink_pre_eq.enable_axis_labels(True)


        labels = ['Pre-EQ (Multipath ISI)', '', '', '', '',
            '', '', '', '', '']
        widths = [1, 1, 1, 1, 1,
            1, 1, 1, 1, 1]
        colors = ["red", "red", "green", "black", "cyan",
            "magenta", "yellow", "dark red", "dark green", "dark blue"]
        styles = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        markers = [0, 0, 0, 0, 0,
            0, 0, 0, 0, 0]
        alphas = [1.0, 1.0, 1.0, 1.0, 1.0,
            1.0, 1.0, 1.0, 1.0, 1.0]

        for i in range(1):
            if len(labels[i]) == 0:
                self.qtgui_const_sink_pre_eq.set_line_label(i, "Data {0}".format(i))
            else:
                self.qtgui_const_sink_pre_eq.set_line_label(i, labels[i])
            self.qtgui_const_sink_pre_eq.set_line_width(i, widths[i])
            self.qtgui_const_sink_pre_eq.set_line_color(i, colors[i])
            self.qtgui_const_sink_pre_eq.set_line_style(i, styles[i])
            self.qtgui_const_sink_pre_eq.set_line_marker(i, markers[i])
            self.qtgui_const_sink_pre_eq.set_line_alpha(i, alphas[i])

        self._qtgui_const_sink_pre_eq_win = sip.wrapinstance(self.qtgui_const_sink_pre_eq.qwidget(), Qt.QWidget)
        self.top_grid_layout.addWidget(self._qtgui_const_sink_pre_eq_win, 2, 0, 2, 2)
        for r in range(2, 4):
            self.top_grid_layout.setRowStretch(r, 1)
        for c in range(0, 2):
            self.top_grid_layout.setColumnStretch(c, 1)
        self.fir_filter_multipath_isi = filter.fir_filter_ccc(1, [1.0+0j, 0+0j, 0+0j, 0+0j, 0+0j, 0+0j, isi_gain * np.exp(1j * np.pi / 4)])
        self.fir_filter_multipath_isi.declare_sample_delay(0)
        self.epy_block_packetizer = epy_block_packetizer.blk(frame_samples=48)
        self.epy_block_mrc = epy_block_mrc.blk(normalize=True, eps=0.05, enable_branch2=enable_branch2, noise_amp=noise_amp, clip_mag=3.0)
        self.epy_block_depacketizer = epy_block_depacketizer.blk(frame_samples=48)
        self.digital_symbol_sync_xx_0 = digital.symbol_sync_cc(
            digital.TED_GARDNER,
            sps,
            0.045,
            1.0,
            1.0,
            1.5,
            2,
            qpsk_const,
            digital.IR_MMSE_8TAP,
            128,
            [])
        self.digital_map_bb_tx = digital.map_bb([0, 1, 3, 2])
        self.digital_map_bb_rx = digital.map_bb([0, 1, 3, 2])
        self.digital_linear_equalizer_0 = digital.linear_equalizer(eq_taps, 2, digital.adaptive_algorithm_lms(qpsk_const, lms_mu).base(), True, [], 'corr_est')
        self.digital_diff_encoder_bb_0 = digital.diff_encoder_bb(4, digital.DIFF_DIFFERENTIAL)
        self.digital_diff_decoder_bb_0 = digital.diff_decoder_bb(4, digital.DIFF_DIFFERENTIAL)
        self.digital_costas_loop_cc_0 = digital.costas_loop_cc(0.0628, 4, False)
        self.digital_constellation_decoder_cb_0 = digital.constellation_decoder_cb(qpsk_const)
        self.digital_chunks_to_symbols_xx_0 = digital.chunks_to_symbols_bc(qpsk_const.points(), 1)
        self.channels_fading_model_2_csi = channels.fading_model( 8, fDTs, False, 0.0, 202 )
        self.channels_fading_model_2 = channels.fading_model( 8, fDTs, False, 0.0, 202 )
        self.channels_fading_model_1_csi = channels.fading_model( 8, fDTs, False, 0.0, 101 )
        self.channels_fading_model_1 = channels.fading_model( 8, fDTs, False, 0.0, 101 )
        self.blocks_wavfile_source_0 = blocks.wavfile_source('test_audio_48k.wav', True)
        self.blocks_unpacked_to_packed_xx_0 = blocks.unpacked_to_packed_bb(2, gr.GR_MSB_FIRST)
        self.blocks_throttle2_0 = blocks.throttle( gr.sizeof_float*1, audio_rate, True, 0 if "auto" == "auto" else max( int(float(0.1) * audio_rate) if "auto" == "time" else int(0.1), 1) )
        self.blocks_selector_lms = blocks.selector(gr.sizeof_gr_complex*1,enable_lms,0)
        self.blocks_selector_lms.set_enabled(True)
        self.blocks_packed_to_unpacked_xx_0 = blocks.packed_to_unpacked_bb(2, gr.GR_MSB_FIRST)
        self.blocks_keep_one_in_n_snr = blocks.keep_one_in_n(gr.sizeof_float*1, 1024)
        self.blocks_keep_one_in_n_0 = blocks.keep_one_in_n(gr.sizeof_gr_complex*1, 2)
        self.blocks_delay_csi_2 = blocks.delay(gr.sizeof_gr_complex*1, ((ntaps - 1) // 2))
        self.blocks_delay_csi_1 = blocks.delay(gr.sizeof_gr_complex*1, ((ntaps - 1) // 2))
        self.blocks_add_xx_2 = blocks.add_vcc(1)
        self.blocks_add_xx_1 = blocks.add_vcc(1)
        self.analog_noise_source_x_2 = analog.noise_source_c(analog.GR_GAUSSIAN, noise_amp, 22)
        self.analog_noise_source_x_1 = analog.noise_source_c(analog.GR_GAUSSIAN, noise_amp, 11)
        self.analog_const_source_csi_2 = analog.sig_source_c(0, analog.GR_CONST_WAVE, 0, 0, 1+0j)
        self.analog_const_source_csi_1 = analog.sig_source_c(0, analog.GR_CONST_WAVE, 0, 0, 1+0j)
        self.analog_agc_xx_0 = analog.agc_cc((1e-3), 1.0, 1.0, 65536)


        ##################################################
        # Connections
        ##################################################
        self.connect((self.analog_agc_xx_0, 0), (self.digital_symbol_sync_xx_0, 0))
        self.connect((self.analog_const_source_csi_1, 0), (self.channels_fading_model_1_csi, 0))
        self.connect((self.analog_const_source_csi_2, 0), (self.channels_fading_model_2_csi, 0))
        self.connect((self.analog_noise_source_x_1, 0), (self.blocks_add_xx_1, 1))
        self.connect((self.analog_noise_source_x_2, 0), (self.blocks_add_xx_2, 1))
        self.connect((self.blocks_add_xx_1, 0), (self.root_raised_cosine_filter_rx1, 0))
        self.connect((self.blocks_add_xx_2, 0), (self.root_raised_cosine_filter_rx2, 0))
        self.connect((self.blocks_delay_csi_1, 0), (self.epy_block_mrc, 2))
        self.connect((self.blocks_delay_csi_2, 0), (self.epy_block_mrc, 3))
        self.connect((self.blocks_keep_one_in_n_0, 0), (self.blocks_selector_lms, 0))
        self.connect((self.blocks_keep_one_in_n_snr, 0), (self.qtgui_number_sink_snr, 0))
        self.connect((self.blocks_packed_to_unpacked_xx_0, 0), (self.digital_diff_encoder_bb_0, 0))
        self.connect((self.blocks_selector_lms, 0), (self.digital_constellation_decoder_cb_0, 0))
        self.connect((self.blocks_selector_lms, 0), (self.qtgui_const_sink_x_0, 0))
        self.connect((self.blocks_throttle2_0, 0), (self.epy_block_packetizer, 0))
        self.connect((self.blocks_unpacked_to_packed_xx_0, 0), (self.epy_block_depacketizer, 0))
        self.connect((self.blocks_wavfile_source_0, 0), (self.blocks_throttle2_0, 0))
        self.connect((self.channels_fading_model_1, 0), (self.blocks_add_xx_1, 0))
        self.connect((self.channels_fading_model_1_csi, 0), (self.blocks_delay_csi_1, 0))
        self.connect((self.channels_fading_model_2, 0), (self.blocks_add_xx_2, 0))
        self.connect((self.channels_fading_model_2_csi, 0), (self.blocks_delay_csi_2, 0))
        self.connect((self.digital_chunks_to_symbols_xx_0, 0), (self.root_raised_cosine_filter_0, 0))
        self.connect((self.digital_constellation_decoder_cb_0, 0), (self.digital_map_bb_rx, 0))
        self.connect((self.digital_costas_loop_cc_0, 0), (self.blocks_selector_lms, 1))
        self.connect((self.digital_diff_decoder_bb_0, 0), (self.blocks_unpacked_to_packed_xx_0, 0))
        self.connect((self.digital_diff_encoder_bb_0, 0), (self.digital_map_bb_tx, 0))
        self.connect((self.digital_linear_equalizer_0, 0), (self.digital_costas_loop_cc_0, 0))
        self.connect((self.digital_map_bb_rx, 0), (self.digital_diff_decoder_bb_0, 0))
        self.connect((self.digital_map_bb_tx, 0), (self.digital_chunks_to_symbols_xx_0, 0))
        self.connect((self.digital_symbol_sync_xx_0, 0), (self.blocks_keep_one_in_n_0, 0))
        self.connect((self.digital_symbol_sync_xx_0, 0), (self.digital_linear_equalizer_0, 0))
        self.connect((self.digital_symbol_sync_xx_0, 0), (self.qtgui_const_sink_pre_eq, 0))
        self.connect((self.epy_block_depacketizer, 1), (self.qtgui_number_sink_plr, 0))
        self.connect((self.epy_block_depacketizer, 0), (self.qtgui_time_sink_x_0, 0))
        self.connect((self.epy_block_mrc, 0), (self.analog_agc_xx_0, 0))
        self.connect((self.epy_block_mrc, 1), (self.blocks_keep_one_in_n_snr, 0))
        self.connect((self.epy_block_mrc, 0), (self.qtgui_freq_sink_x_0, 1))
        self.connect((self.epy_block_packetizer, 0), (self.blocks_packed_to_unpacked_xx_0, 0))
        self.connect((self.fir_filter_multipath_isi, 0), (self.channels_fading_model_1, 0))
        self.connect((self.fir_filter_multipath_isi, 0), (self.channels_fading_model_2, 0))
        self.connect((self.root_raised_cosine_filter_0, 0), (self.fir_filter_multipath_isi, 0))
        self.connect((self.root_raised_cosine_filter_0, 0), (self.qtgui_freq_sink_x_0, 0))
        self.connect((self.root_raised_cosine_filter_rx1, 0), (self.epy_block_mrc, 0))
        self.connect((self.root_raised_cosine_filter_rx2, 0), (self.epy_block_mrc, 1))


    def closeEvent(self, event):
        self.settings = Qt.QSettings("gnuradio/flowgraphs", "iem_transceiver_gui")
        self.settings.setValue("geometry", self.saveGeometry())
        self.stop()
        self.wait()

        event.accept()

    def get_sym_rate(self):
        return self.sym_rate

    def set_sym_rate(self, sym_rate):
        self.sym_rate = sym_rate
        self.root_raised_cosine_filter_0.set_taps(firdes.root_raised_cosine(self.sps, self.samp_rate, self.sym_rate, self.alpha, self.ntaps))
        self.root_raised_cosine_filter_rx1.set_taps(firdes.root_raised_cosine(1, self.samp_rate, self.sym_rate, self.alpha, self.ntaps))
        self.root_raised_cosine_filter_rx2.set_taps(firdes.root_raised_cosine(1, self.samp_rate, self.sym_rate, self.alpha, self.ntaps))

    def get_sps(self):
        return self.sps

    def set_sps(self, sps):
        self.sps = sps
        self.digital_symbol_sync_xx_0.set_sps(self.sps)
        self.root_raised_cosine_filter_0.set_taps(firdes.root_raised_cosine(self.sps, self.samp_rate, self.sym_rate, self.alpha, self.ntaps))

    def get_samp_rate(self):
        return self.samp_rate

    def set_samp_rate(self, samp_rate):
        self.samp_rate = samp_rate
        self.qtgui_freq_sink_x_0.set_frequency_range(0, self.samp_rate)
        self.root_raised_cosine_filter_0.set_taps(firdes.root_raised_cosine(self.sps, self.samp_rate, self.sym_rate, self.alpha, self.ntaps))
        self.root_raised_cosine_filter_rx1.set_taps(firdes.root_raised_cosine(1, self.samp_rate, self.sym_rate, self.alpha, self.ntaps))
        self.root_raised_cosine_filter_rx2.set_taps(firdes.root_raised_cosine(1, self.samp_rate, self.sym_rate, self.alpha, self.ntaps))

    def get_qpsk_const(self):
        return self.qpsk_const

    def set_qpsk_const(self, qpsk_const):
        self.qpsk_const = qpsk_const
        self.digital_constellation_decoder_cb_0.set_constellation(self.qpsk_const)

    def get_ntaps(self):
        return self.ntaps

    def set_ntaps(self, ntaps):
        self.ntaps = ntaps
        self.blocks_delay_csi_1.set_dly(int(((self.ntaps - 1) // 2)))
        self.blocks_delay_csi_2.set_dly(int(((self.ntaps - 1) // 2)))
        self.root_raised_cosine_filter_0.set_taps(firdes.root_raised_cosine(self.sps, self.samp_rate, self.sym_rate, self.alpha, self.ntaps))
        self.root_raised_cosine_filter_rx1.set_taps(firdes.root_raised_cosine(1, self.samp_rate, self.sym_rate, self.alpha, self.ntaps))
        self.root_raised_cosine_filter_rx2.set_taps(firdes.root_raised_cosine(1, self.samp_rate, self.sym_rate, self.alpha, self.ntaps))

    def get_noise_amp(self):
        return self.noise_amp

    def set_noise_amp(self, noise_amp):
        self.noise_amp = noise_amp
        self.analog_noise_source_x_1.set_amplitude(self.noise_amp)
        self.analog_noise_source_x_2.set_amplitude(self.noise_amp)
        self.epy_block_mrc.noise_amp = self.noise_amp

    def get_lms_mu(self):
        return self.lms_mu

    def set_lms_mu(self, lms_mu):
        self.lms_mu = lms_mu

    def get_isi_gain(self):
        return self.isi_gain

    def set_isi_gain(self, isi_gain):
        self.isi_gain = isi_gain
        self.fir_filter_multipath_isi.set_taps([1.0+0j, 0+0j, 0+0j, 0+0j, 0+0j, 0+0j, self.isi_gain * np.exp(1j * np.pi / 4)])

    def get_fDTs(self):
        return self.fDTs

    def set_fDTs(self, fDTs):
        self.fDTs = fDTs
        self.channels_fading_model_1.set_fDTs(self.fDTs)
        self.channels_fading_model_1_csi.set_fDTs(self.fDTs)
        self.channels_fading_model_2.set_fDTs(self.fDTs)
        self.channels_fading_model_2_csi.set_fDTs(self.fDTs)

    def get_eq_taps(self):
        return self.eq_taps

    def set_eq_taps(self, eq_taps):
        self.eq_taps = eq_taps

    def get_enable_lms(self):
        return self.enable_lms

    def set_enable_lms(self, enable_lms):
        self.enable_lms = enable_lms
        self._enable_lms_callback(self.enable_lms)
        self.blocks_selector_lms.set_input_index(self.enable_lms)

    def get_enable_branch2(self):
        return self.enable_branch2

    def set_enable_branch2(self, enable_branch2):
        self.enable_branch2 = enable_branch2
        self._enable_branch2_callback(self.enable_branch2)
        self.epy_block_mrc.enable_branch2 = self.enable_branch2

    def get_audio_rate(self):
        return self.audio_rate

    def set_audio_rate(self, audio_rate):
        self.audio_rate = audio_rate
        self.blocks_throttle2_0.set_sample_rate(self.audio_rate)
        self.qtgui_time_sink_x_0.set_samp_rate(self.audio_rate)

    def get_alpha(self):
        return self.alpha

    def set_alpha(self, alpha):
        self.alpha = alpha
        self.root_raised_cosine_filter_0.set_taps(firdes.root_raised_cosine(self.sps, self.samp_rate, self.sym_rate, self.alpha, self.ntaps))
        self.root_raised_cosine_filter_rx1.set_taps(firdes.root_raised_cosine(1, self.samp_rate, self.sym_rate, self.alpha, self.ntaps))
        self.root_raised_cosine_filter_rx2.set_taps(firdes.root_raised_cosine(1, self.samp_rate, self.sym_rate, self.alpha, self.ntaps))




def main(top_block_cls=iem_transceiver_gui, options=None):

    qapp = Qt.QApplication(sys.argv)

    tb = top_block_cls()
    snippets_main_after_init(tb)
    tb.start()
    tb.flowgraph_started.set()

    tb.show()

    def sig_handler(sig=None, frame=None):
        tb.stop()
        tb.wait()

        Qt.QApplication.quit()

    signal.signal(signal.SIGINT, sig_handler)
    signal.signal(signal.SIGTERM, sig_handler)

    timer = Qt.QTimer()
    timer.start(500)
    timer.timeout.connect(lambda: None)

    qapp.exec_()

if __name__ == '__main__':
    main()
