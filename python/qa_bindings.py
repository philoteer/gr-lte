#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Regression coverage for the complete SWIG-to-pybind11 public block API."""

from pathlib import Path
import re

from gnuradio import analog, gr, gr_unittest
import lte


class qa_bindings(gr_unittest.TestCase):
    def test_all_block_constructors_and_inheritance(self):
        sig = analog.sig_source_c(1.92e6, analog.GR_COS_WAVE, 0, 1)
        positions, values = lte.frame_pilot_value_and_position(6, 124, 1, 0)
        constructors = {
            "bch_crc_check_ant_chooser_bb": (),
            "channel_estimator_vcvc": (1, 72, "symbol", "pilots", positions, values),
            "crc_check_vbvb": (24, 0),
            "descrambler_vfvf": ("subframe", "descr", 32),
            "extract_subcarriers_vcvc": (6, 128),
            "layer_demapper_vcvc": (2, 240, "tx_diversity"),
            "mib_unpack_vbm": (),
            "mimo_pss_coarse_control": (1,),
            "mimo_pss_coarse_sync": (4, 1),
            "mimo_pss_fine_sync": (128, 1, 0),
            "mimo_pss_freq_sync": (128, 1, sig),
            "mimo_pss_tagger": (128,),
            "mimo_remove_cp": (128, 1, "symbol"),
            "mimo_sss_calculator": (1,),
            "mimo_sss_symbol_selector": (128, 1),
            "mimo_sss_tagger": (128, 1),
            "pbch_demux_vcvc": (6, 1),
            "pbch_descrambler_vfvf": ("frame",),
            "pcfich_demux_vcvc": (6, "symbol", "subframe", "cell_id"),
            "pcfich_unpack_vfm": ("subframe", "cfi"),
            "pre_decoder_vcvc": (1, 2, 240, "tx_diversity"),
            "pss_calculator_vcm": (128,),
            "pss_symbol_selector_cvc": (128,),
            "pss_tagger_cc": (128,),
            "qpsk_soft_demod_vcvf": (240,),
            "remove_cp_cvc": (128, "slot"),
            "repeat_message_source_vf": (1920,),
            "rough_symbol_sync_cc": (128, 1),
            "sss_calculator_vcm": (128, "N_id_2", "offset"),
            "sss_symbol_selector_cvc": (128,),
            "sss_tagger_cc": (128,),
            "subblock_deinterleaver_vfvf": (40, 3),
            "sync_frequency_c": (sig, 128),
        }
        headers = Path(__file__).resolve().parent.parent / "include/lte"
        public_blocks = {
            path.stem for path in headers.glob("*.h")
            if "static sptr" in path.read_text()
        }
        self.assertEqual(set(constructors), public_blocks)
        for name, args in constructors.items():
            with self.subTest(block=name):
                cls = getattr(lte, name)
                block = cls(*args)
                self.assertIsInstance(block, gr.block)
                self.assertIsInstance(block.to_basic_block(), gr.gr_python.basic_block)
                self.assertGreaterEqual(block.unique_id(), 0)
                self.assertTrue(block.name())
                # Cover methods, not just the make() factory. A parser-less
                # bindtool run silently drops this part of the public API.
                text = re.sub(r"/\*.*?\*/", "", (headers / (name + ".h")).read_text(),
                              flags=re.S)
                for method in re.findall(r"\b(\w+)\s*\([^;]*?\)\s*(?:const\s*)?=\s*0",
                                         text):
                    self.assertTrue(callable(getattr(block, method)), method)
        for helper, methods in (
                ("correlator", ("execute", "get_maximum")),
                ("pss", ("gen_pss_t", "gen_conj_pss_t", "zc"))):
            for method in methods:
                self.assertTrue(callable(getattr(getattr(lte, helper), method)))

    def test_setters_getters_and_keyword_defaults(self):
        for block in (lte.layer_demapper_vcvc(2, 240, "tx_diversity"),
                      lte.pre_decoder_vcvc(1, 2, 240, "tx_diversity")):
            block.set_N_ant(1)
            self.assertEqual(block.get_N_ant(), 1)
            block.set_decoding_style("tx_diversity")
            self.assertEqual(block.get_decoding_style(), "tx_diversity")
        positions, values = lte.frame_pilot_value_and_position(6, 124, 1, 0)
        estimator = lte.channel_estimator_vcvc(
            rxant=1, subcarriers=72, tag_key="symbol", msg_buf_name="pilots",
            pilot_carriers=positions, pilot_symbols=values)
        estimator.set_pilot_map(positions, values)
        self.assertEqual(estimator.get_pilot_carriers(), positions)
        descrambler = lte.descrambler_vfvf("subframe", "descr", 32)
        descrambler.set_descr_seqs([[1.0] * 32] * 10)
        pbch = lte.pbch_descrambler_vfvf(key="frame")
        pbch.set_cell_id(124)
        self.assertEqual(len(pbch.pn_sequence()), 1920)
        lte.pbch_demux_vcvc(6, 1).set_cell_id(124)
        lte.pcfich_demux_vcvc(6, "symbol", "subframe", "cell_id").set_cell_id(124)
        cfi = lte.pcfich_unpack_vfm("subframe", "cfi")
        cfi.activate_debug_mode(True)
        self.assertEqual(cfi.cfi_results(), [])
        tagger = lte.pss_tagger_cc(fftl=128)
        tagger.set_half_frame_start(0)
        tagger.set_N_id_2(1)
        tagger.lock()
        tagger.unlock()
        sss = lte.sss_calculator_vcm(128, "N_id_2", "offset")
        self.assertIsInstance(sss.get_cell_id(), int)
        self.assertIsInstance(sss.get_frame_start(), int)


if __name__ == "__main__":
    gr_unittest.run(qa_bindings)
