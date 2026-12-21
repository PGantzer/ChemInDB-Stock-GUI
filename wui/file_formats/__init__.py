"""
Formats of the stock files uploaded on the Update page.

A format reads an uploaded file into a DataFrame whose columns are the keys of COLUMNS; the rest of the import
doesn't depend on the format. Choose it with GUI_FILE_FORMAT="module:Class" in .env (default: SimpleCSV).
To add one, write a FileFormat subclass in any importable module.
"""
from importlib import import_module
from typing import BinaryIO

import pandas as pd

COLUMNS = {   # StoredChemical attribute: label shown to users
    'barcode': 'Barcode', 'chemical_name': 'Chemical name', 'maker': 'Maker', 'CAS': 'CAS No.',
    'quantity': 'Quantity', 'quantity_unit': 'Quantity unit', 'storage_place': 'Storage place',
    'storage_place_precise': 'Precise storage place', 'entry_date': 'Entry date',
}


class FileFormat:
    description = ''           # shown on the Update page
    extensions = ('.csv',)     # accepted file name endings, lower case

    def read(self, file: BinaryIO) -> pd.DataFrame:
        """The file's rows, with the COLUMNS keys as column names: quantity as float, the others as str or NaN."""
        raise NotImplementedError

    def line(self, index) -> int:
        """Line number in the file of the row with this DataFrame index, for messages."""
        return index + 2   # after the line of column names


def load_file_format(spec: str) -> FileFormat:
    """The format named by GUI_FILE_FORMAT, as "module:Class"."""
    module, _, name = spec.partition(':')
    try:
        cls = getattr(import_module(module), name)
    except (ImportError, AttributeError, ValueError) as e:
        raise RuntimeError(f'GUI_FILE_FORMAT={spec!r} names no format: {e}') from e
    if not (isinstance(cls, type) and issubclass(cls, FileFormat)):
        raise RuntimeError(f'GUI_FILE_FORMAT={spec!r} is not a FileFormat subclass')
    return cls()
