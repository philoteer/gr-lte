# Utilities for reading values in header files (GNU Radio 3.9 gr_modtool).

from argparse import ArgumentParser
import re


class PybindHeaderParser:
    def __init__(self, pathname):
        with open(pathname, 'r') as f:
            self.file_txt = f.read()

    def get_flag_automatic(self):
        m = re.search(r'BINDTOOL_GEN_AUTOMATIC\(([^\s])\)', self.file_txt)
        return bool(m and m.group(1) == '1')

    def get_flag_pygccxml(self):
        m = re.search(r'BINDTOOL_USE_PYGCCXML\(([^\s])\)', self.file_txt)
        return bool(m and m.group(1) == '1')

    def get_header_filename(self):
        m = re.search(r'BINDTOOL_HEADER_FILE\(([^\s]*)\)', self.file_txt)
        return m.group(1) if m else None

    def get_header_file_hash(self):
        m = re.search(r'BINDTOOL_HEADER_FILE_HASH\(([^\s]*)\)', self.file_txt)
        return m.group(1) if m else None

    def get_flags(self):
        return f'{self.get_flag_automatic()};{self.get_flag_pygccxml()};{self.get_header_filename()};{self.get_header_file_hash()};'


if __name__ == "__main__":
    parser = ArgumentParser(description='Read pybind header synchronization metadata')
    parser.add_argument("function", choices=[
        "flag_auto", "flag_pygccxml", "header_filename", "header_file_hash", "all"])
    parser.add_argument("pathname")
    args = parser.parse_args()
    header = PybindHeaderParser(args.pathname)
    method = "get_flags" if args.function == "all" else "get_" + args.function
    # The CLI spells the automatic-generation flag differently from the method.
    if args.function == "flag_auto":
        method = "get_flag_automatic"
    print(getattr(header, method)())
