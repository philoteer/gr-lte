#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# Copyright 2014, 2015 Communications Engineering Lab (CEL) / Karlsruhe Institute of Technology (KIT)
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

import glob
import os
import subprocess


def preserve_vector_lengths(filename):
    # GRC 3.8.1 writes evaluated (constant) hierarchical port lengths. Restore
    # the pad expressions so, for example, N_rb_dl=6 does not retain the
    # N_rb_dl=50 default's vector length in the generated block definition.
    from gnuradio import gr
    from gnuradio.grc.core.platform import Platform
    from gnuradio.grc.core.generator.hier_block import get_hier_block_io
    from gnuradio.grc.core.generator.FlowGraphProxy import FlowGraphProxy
    from gnuradio.grc.core.io import yaml

    platform = Platform(version=gr.version(), version_parts=gr.version().split("."),
                        prefs=gr.prefs())
    platform.build_library()
    flowgraph = platform.make_flow_graph()
    flowgraph.import_data(platform.parse_flow_graph(filename))
    flowgraph.rewrite()
    block_file = os.path.join(platform.config.hier_block_lib_dir,
                              flowgraph.get_option("id") + ".block.yml")
    with open(block_file) as source:
        data = yaml.safe_load(source)
    for direction in ("inputs", "outputs"):
        ports = list(get_hier_block_io(FlowGraphProxy(flowgraph), direction))
        if len(ports) != len(data[direction]):
            raise RuntimeError("Hierarchical port count mismatch: " + filename)
        for entry, port in zip(data[direction], ports):
            if port.domain == "stream":
                expression = port.parent.params["vlen"].get_value()
                entry["vlen"] = "${ " + expression + " }"
    with open(block_file, "w") as output:
        output.write(yaml.dump(data))


def main():
    hier_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hier_blocks")
    files = sorted(glob.glob(os.path.join(hier_dir, "*.grc")))
    # GNU Radio 3.8 must discover this dependency before compiling PBCH decoders.
    descrambler = os.path.join(hier_dir, "lte_pbch_descrambler.grc")
    files.remove(descrambler)
    files.insert(0, descrambler)
    for file in files:
        # 3.10 defaults to the current directory; explicitly select the user
        # hierarchy directory (including a configured GRC_HIER_PATH).
        proc = ["grcc", "--user-lib-dir", file]
        print(proc, flush=True)
        subprocess.check_call(proc)
        preserve_vector_lengths(file)

if __name__ == "__main__":
    main()
