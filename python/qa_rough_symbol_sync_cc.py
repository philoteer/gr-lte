#!/usr/bin/env python
# -*- coding: utf-8 -*-
# 
# Copyright 2013 Communications Engineering Lab (CEL) / Karlsruhe Institute of Technology (KIT)
# 
# This is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 3, or (at your option)
# any later version.
# 
# This software is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
# 
# You should have received a copy of the GNU General Public License
# along with this software; see the file COPYING.  If not, write to
# the Free Software Foundation, Inc., 51 Franklin Street,
# Boston, MA 02110-1301, USA.
# 

from gnuradio import blocks, gr, gr_unittest
import lte

class qa_rough_symbol_sync_cc (gr_unittest.TestCase):

    def setUp (self):
        self.tb = gr.top_block ()

    def tearDown (self):
        self.tb = None

    def test_001_t (self):
        # set up fg
        self.tb.run ()
        # check data

    def test_short_scheduler_output_windows(self):
        # The 3.10 scheduler can offer fewer items than the correlator's
        # 132-item acquisition step. Input lookahead is not output capacity.
        for max_items in (7, 64):
            for vlen in (1, 2):
                with self.subTest(max_items=max_items, vlen=vlen):
                    data = [complex((i % 31) / 31.0, (i % 17) / 17.0)
                            for i in range(4096 * vlen)]
                    tb = gr.top_block()
                    source = blocks.vector_source_c(data, True, vlen)
                    sync = lte.rough_symbol_sync_cc(128, vlen)
                    sink = blocks.vector_sink_c(vlen)
                    tb.connect(source, sync,
                               blocks.head(gr.sizeof_gr_complex * vlen, 1024), sink)
                    tb.run(max_items)
                    self.assertEqual(len(sink.data()), 1024 * vlen)
                    self.assertComplexTuplesAlmostEqual(
                        tuple(sink.data()), tuple(data[:1024 * vlen]), 6)


if __name__ == '__main__':
    gr_unittest.run(qa_rough_symbol_sync_cc, "qa_rough_symbol_sync_cc.xml")
