#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later

from gnuradio import analog, blocks, gr, gr_unittest
import lte
import lte_test
import numpy as np
import pmt
from unittest.mock import patch


class qa_python_package(gr_unittest.TestCase):
    def test_python_exports(self):
        self.assertTrue(callable(lte.bch_viterbi_vfvb))
        self.assertTrue(callable(lte.pbch_scramble_sequencer_m))
        self.assertTrue(callable(lte.pcfich_scramble_sequencer_m))
        pilots = lte.rs_map_generator_m("cell_id", "pilots", 6, 0)
        self.assertEqual(len(pilots.frame_pilot_value_and_position(6, 124, 1, 0)[0]), 140)
        with patch.object(pilots, "message_port_pub") as publish:
            pilots.handle_msg(pmt.from_long(124))
            publish.assert_called_once()
            _, pilot_map = publish.call_args[0]
            self.assertEqual(pmt.length(pmt.nth(0, pilot_map)), 140)
            self.assertTrue(pmt.eq(pmt.nth(1, pmt.nth(0, pilot_map)), pmt.PMT_F))

    def test_signal_source_bindings(self):
        sig = analog.sig_source_c(1.92e6, analog.GR_COS_WAVE, 0, 1)
        for sync in (lte.sync_frequency_c(sig, 128, "cp_sync"),
                     lte.mimo_pss_freq_sync(128, 1, sig)):
            tb = gr.top_block()
            tb.connect(blocks.vector_source_c([0j] * 19200), sync)
            tb.run()
            self.assertEqual(sync.nitems_read(0), 19200)

    def test_scrambling_messages(self):
        # Check the Python 3 package imports and PMT conversion on the receive path.
        for cls, port, length in ((lte.pbch_scramble_sequencer_m, "vector", 1920),
                                  (lte.pcfich_scramble_sequencer_m, "descr", 10)):
            sequencer = cls()
            with patch.object(sequencer, "message_port_pub") as publish:
                sequencer.handle_msg(pmt.from_long(124))
                publish.assert_called_once()
                out_port, sequence = publish.call_args[0]
                self.assertEqual(pmt.symbol_to_string(out_port), port)
                self.assertEqual(pmt.length(sequence), length)
                sequencer.handle_msg(pmt.from_long(124))
                publish.assert_called_once()
        self.assertEqual(lte.encode_nrz(lte.generate_pn_sequence(1920, 124)),
                         lte_test.nrz_encoding(lte_test.pn_generator(1920, 124)))

    def test_python3_reference_helpers(self):
        symbol = np.ones(72, dtype=complex)
        samples = lte_test.transform_symbol_to_time_domain(symbol, 128, 0)
        self.assertEqual(len(samples), 138)
        decoded = lte_test.pre_decoding([1 + 0j, 1 + 0j],
                                       [[1 + 0j] * 2, [1 + 0j] * 2],
                                       2, "tx_diversity")
        self.assertEqual(tuple(map(len, decoded)), (1, 1))
        self.assertEqual(lte_test.get_n_reg_available(2, 6, 2, 1), 41)
        self.assertIsInstance(lte_test.get_n_reg_available(2, 6, 2, 1), int)
        frames = lte_test.generate_frames(124, 6, 2, 1, 0)
        self.assertEqual(np.shape(frames), (1, 2, 140, 72))

    def test_channel_estimator_first_short_batch(self):
        # A real receiver can start with just one pilot-bearing OFDM vector.
        # The old -1 previous-symbol sentinel must never index a pilot store.
        positions, values = lte.frame_pilot_value_and_position(6, 124, 1, 0)
        symbol = [0j] * 72
        for position, value in zip(positions[0], values[0]):
            symbol[position] = value
        tag = lte_test.generate_tag("symbol", "qa", 0, 0)
        source = blocks.vector_source_c(symbol, False, 72, [tag])
        estimator = lte.channel_estimator_vcvc(1, 72, "symbol", "pilots",
                                              positions, values)
        sink = blocks.vector_sink_c(72)
        tb = gr.top_block()
        tb.connect(source, estimator, sink)
        tb.run()
        self.assertComplexTuplesAlmostEqual(sink.data(), (1 + 0j,) * 72, 5)


if __name__ == "__main__":
    gr_unittest.run(qa_python_package)
