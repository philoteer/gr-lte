#
# Copyright 2010-2012 Free Software Foundation, Inc.
#
# Based on the GNU Radio 3.9 gr_modtool docstring pipeline.
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""Extract Doxygen documentation and populate pybind11 docstring templates."""

import os
import glob
import re
import json
import xml.etree.ElementTree as ET
from argparse import ArgumentParser

def description(element):
    """Read paragraphs using Python 3, without the old SWIG/Python 2 XML parser."""
    parts = []
    for tag in ("briefdescription", "detaileddescription"):
        for paragraph in element.findall("./" + tag + "/para"):
            text = "".join(paragraph.itertext()).strip()
            if text:
                parts.append(text)
    return "\n\n".join(parts)


def get_docstrings_dict(xml_path):
    output = {}
    index = ET.parse(os.path.join(xml_path, "index.xml"))
    for entry in index.findall("compound"):
        if entry.get("kind") not in ("class", "struct", "namespace"):
            continue
        filename = os.path.join(xml_path, entry.get("refid") + ".xml")
        compound = ET.parse(filename).find("compounddef")
        name = compound.findtext("compoundname")
        output[name] = description(compound)
        for member in compound.findall("./sectiondef/memberdef"):
            if member.get("kind") != "function":
                continue
            member_name = name + "::" + member.findtext("name")
            output[member_name] = description(member)
            if member.findtext("name") == "make":
                output[name] += "\n\nConstructor Specific Documentation:\n\n" + output[member_name]
    return output


def sub_docstring_in_pydoc_h(pydoc_files, docstrings_dict, output_dir, filter_str=None):
    if filter_str:
        docstrings_dict = {
            k: v for k, v in docstrings_dict.items() if k.startswith(filter_str)}
    with open(os.path.join(output_dir, 'docstring_status'), 'w') as status_file:
        for pydoc_file in pydoc_files:
            if filter_str:
                filter_str2 = "::".join((filter_str, os.path.split(
                    pydoc_file)[-1].split('_pydoc_template.h')[0]))
                docstrings_dict2 = {
                    k: v for k, v in docstrings_dict.items() if k.startswith(filter_str2)}
            else:
                docstrings_dict2 = docstrings_dict
            file_in = open(pydoc_file, 'r').read()
            for key, value in docstrings_dict2.items():
                file_in_tmp = file_in
                try:
                    doc_key = '_'.join(key.split("::"))
                    regexp = re.compile(
                        r'(__doc_{} =\s*R\"doc\().*?(\)doc\")'.format(re.escape(doc_key)),
                        re.DOTALL)
                    file_in, nsubs = regexp.subn(
                        lambda match: match[1] + value + match[2], file_in, count=1)
                    if nsubs == 1:
                        status_file.write("PASS: " + pydoc_file + "\n")
                except Exception:
                    status_file.write("FAIL: " + pydoc_file + "\n")
                    file_in = file_in_tmp
            output_pathname = os.path.join(output_dir, os.path.basename(
                pydoc_file).replace('_template.h', '.h'))
            with open(output_pathname, 'w') as file_out:
                file_out.write(file_in)


def copy_docstring_templates(pydoc_files, output_dir):
    with open(os.path.join(output_dir, 'docstring_status'), 'w') as status_file:
        for pydoc_file in pydoc_files:
            file_in = open(pydoc_file, 'r').read()
            output_pathname = os.path.join(output_dir, os.path.basename(
                pydoc_file).replace('_template.h', '.h'))
            with open(output_pathname, 'w') as file_out:
                file_out.write(file_in)
        status_file.write("DONE")


if __name__ == "__main__":
    parser = ArgumentParser(description='Populate pybind11 docstrings from Doxygen XML')
    parser.add_argument("function", choices=["scrape", "sub", "copy"])
    parser.add_argument("--xml_path")
    parser.add_argument("--bindings_dir")
    parser.add_argument("--output_dir")
    parser.add_argument("--json_path")
    parser.add_argument("--filter", default=None)
    args = parser.parse_args()
    if args.function == 'scrape':
        with open(args.json_path, 'w') as fp:
            json.dump(get_docstrings_dict(args.xml_path), fp)
    elif args.function == 'sub':
        with open(args.json_path, 'r') as fp:
            docstrings_dict = json.load(fp)
        pydoc_files = glob.glob(os.path.join(args.bindings_dir, '*_pydoc_template.h'))
        sub_docstring_in_pydoc_h(pydoc_files, docstrings_dict, args.output_dir, args.filter)
    else:
        pydoc_files = glob.glob(os.path.join(args.bindings_dir, '*_pydoc_template.h'))
        copy_docstring_templates(pydoc_files, args.output_dir)
