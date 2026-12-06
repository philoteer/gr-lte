#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later

import glob
import contextlib
import importlib
import inspect
import io
import os
from pathlib import Path
import py_compile
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from gnuradio import blocks, gr, gr_unittest
import lte
import lte_test
import numpy as np
import pmt


class qa_grc(gr_unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which("grcc"):
            raise unittest.SkipTest("GNU Radio Companion compiler is not installed")
        cls.source = Path(__file__).resolve().parent.parent
        cls.temp = tempfile.TemporaryDirectory(prefix="gr-lte-grc-")
        cls.addClassCleanup(cls.temp.cleanup)
        env = {
            "GRC_HIER_PATH": cls.temp.name,
            "GRC_BLOCKS_PATH": str(cls.source / "grc"),
        }
        cls.environment = patch.dict(os.environ, env)
        cls.environment.start()
        cls.addClassCleanup(cls.environment.stop)
        subprocess.check_call([sys.executable,
                               str(cls.source / "examples/hier_block_install_helper.py")])
        sys.path.insert(0, cls.temp.name)
        cls.addClassCleanup(sys.path.remove, cls.temp.name)

    def test_generate_and_construct_hierarchies(self):
        sources = glob.glob(str(self.source / "examples/hier_blocks/*.grc"))
        generated = glob.glob(os.path.join(self.temp.name, "*.py"))
        self.assertEqual(len(sources), len(generated))
        for filename in generated:
            with self.subTest(block=filename):
                py_compile.compile(filename, doraise=True)
                name = Path(filename).stem
                cls = getattr(importlib.import_module(name), name)
                params = inspect.signature(cls).parameters
                kwargs = {key: value for key, value in
                          (("fftlen", 128), ("N_rb_dl", 6), ("rxant", 2))
                          if key in params}
                self.assertIsNotNone(cls(**kwargs))

    def test_parameterized_top_level_ports(self):
        # In 3.8.1 grcc otherwise freezes hierarchical vlen to the default
        # bandwidth (50 RB), breaking the 6-RB MIMO example.
        from gnuradio.grc.core.platform import Platform
        platform = Platform(version=gr.version(), version_parts=gr.version().split("."),
                            prefs=gr.prefs())
        platform.build_library()
        for name in ("lte_top_block_siso_m",
                     "lte_top_block_mimo_2tx", "lte_top_block_mimo_4tx"):
            with self.subTest(flowgraph=name):
                filename = str(self.source / "examples" / (name + ".grc"))
                flowgraph = platform.make_flow_graph()
                data = platform.parse_flow_graph(filename)
                if name == "lte_top_block_siso_m" and "limesdr_source" not in platform.blocks:
                    # The optional gr-limesdr OOT is not needed to validate the
                    # receiver/Qt code. Substitute only the RF source in memory.
                    for block in data["blocks"]:
                        if block["id"] == "limesdr_source":
                            block["id"] = "blocks_null_source"
                            block["parameters"] = {"type": "complex"}
                flowgraph.import_data(data)
                flowgraph.grc_file_path = filename
                flowgraph.rewrite()
                flowgraph.validate()
                self.assertTrue(flowgraph.is_valid(), list(flowgraph.iter_error_messages()))
                generator = platform.Generator(flowgraph, self.temp.name)
                generator.write()
                py_compile.compile(generator.file_path, doraise=True)

    def test_generated_bch_decoder(self):
        from lte_bch_decoder import lte_bch_decoder
        for antennas in (1, 2, 4):
            with self.subTest(antennas=antennas):
                expected, encoded = [], []
                for sfn in range(0, 32, 4):
                    mib = lte_test.pack_mib(6, 0, 1.0, sfn)
                    expected.extend(mib)
                    encoded.extend(lte_test.nrz_encoding(lte_test.encode_bch(mib, antennas)))
                tb = gr.top_block()
                decoder = lte_bch_decoder()
                bits, ant = blocks.vector_sink_b(24), blocks.vector_sink_b()
                tb.connect(blocks.vector_source_f(encoded, False, 120), decoder)
                tb.connect((decoder, 0), bits)
                tb.connect((decoder, 1), ant)
                tb.run()
                self.assertEqual(tuple(bits.data()), tuple(expected))
                self.assertEqual(tuple(ant.data()), (antennas,) * 8)

    def test_generated_receiver(self):
        from lte_test import lte_phy
        from lte_test.lte_test import transform_to_time_domain
        from lte_pss_sync import lte_pss_sync
        from lte_cp_ffo_sync import lte_cp_ffo_sync
        from lte_sss_sync import lte_sss_sync
        from lte_ofdm_demodulator import lte_ofdm_demodulator
        from lte_channel_estimator import lte_channel_estimator
        from lte_pbch_decoder import lte_pbch_decoder
        from lte_bch_decoder import lte_bch_decoder

        frames = []
        for sfn in range(80):
            frame = lte_phy.generate_phy_frame(124, 6, 2)
            bits = lte_test.encode_bch(lte_test.pack_mib(6, 0, 1.0, sfn), 2)
            pbch_symbols = lte_test.encode_pbch(bits, 124, 2, "tx_diversity")
            with contextlib.redirect_stdout(io.StringIO()):
                for antenna in range(2):
                    lte_test.map_pbch_to_frame_layer(frame[antenna], pbch_symbols[antenna],
                                                   124, sfn, antenna)
                time_samples = transform_to_time_domain(frame, 128)
            frames.append(time_samples[0] + (0.4 + 0.25j) * time_samples[1])
        # Exercise acquisition at a nonzero, initially unknown frame offset.
        samples = np.concatenate([np.zeros(1234, complex)] + frames)
        tb = gr.top_block()
        source = blocks.vector_source_c(samples.tolist(), False)
        throttle = blocks.throttle(gr.sizeof_gr_complex, 1.92e6)
        rough = lte.rough_symbol_sync_cc(128, 1, "qa_rough")
        pss, cp, sss = lte_pss_sync(128), lte_cp_ffo_sync(128), lte_sss_sync(6, 128)
        ofdm = lte_ofdm_demodulator(6, 128, "slot")
        estimator = lte_channel_estimator(6, "slot", 0)
        pbch, bch, mib = lte_pbch_decoder(6), lte_bch_decoder(), lte.mib_unpack_vbm()
        tb.connect(source, throttle, rough, pss, cp, sss, ofdm)
        tb.connect(ofdm, estimator)
        tb.connect(ofdm, (pbch, 0))
        tb.connect((estimator, 0), (pbch, 1))
        tb.connect((estimator, 1), (pbch, 2))
        tb.connect(pbch, bch)
        tb.connect((bch, 0), (mib, 0))
        tb.connect((bch, 1), (mib, 1))
        tb.msg_connect(sss, "cell_id", estimator, "cell_id")
        tb.msg_connect(sss, "cell_id", pbch, "cell_id")
        debug = {}
        for port in ("N_ant", "N_rb_dl", "SFN"):
            debug[port] = blocks.message_debug()
            tb.msg_connect(mib, port, debug[port], "store")
        # The scrambling-message source is continuous; explicitly stop it
        # once the finite IQ has had time to drain.
        timer = threading.Timer(len(samples) / 1.92e6 + 1.0, tb.stop)
        tb.start()
        timer.start()
        try:
            tb.wait()
        finally:
            timer.cancel()
            tb.stop()
            tb.wait()
        values = {key: [pmt.to_long(pmt.cdr(sink.get_message(i)))
                        for i in range(sink.num_messages())]
                  for key, sink in debug.items()}
        self.assertIn(2, values["N_ant"])
        self.assertIn(6, values["N_rb_dl"])
        self.assertGreaterEqual(len(values["SFN"]), 10)
        self.assertTrue(all(0 <= sfn < 80 for sfn in values["SFN"]))


if __name__ == "__main__":
    gr_unittest.run(qa_grc)
