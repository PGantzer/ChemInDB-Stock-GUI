import pandas as pd

from . import COLUMNS, FileFormat


class SimpleCSV(FileFormat):
    """Comma-separated UTF-8 file, with a first line naming the columns."""
    description = ('CSV file, UTF-8, comma-separated. First line: the column names '
                   + ', '.join(COLUMNS) + '. One container per line. Dates as YYYY-MM-DD.')

    def read(self, file):
        df = pd.read_csv(file,
                         encoding='utf-8-sig',
                         dtype={c: 'float' if c == 'quantity' else 'str' for c in COLUMNS})
        df.columns = df.columns.str.strip()
        return df
