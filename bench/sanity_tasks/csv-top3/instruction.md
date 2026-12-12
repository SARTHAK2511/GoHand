Write a Python 3 script `/app/solve.py` that reads the CSV file `/app/data.csv` (header: `name,dept,salary,age`)
and prints the three rows with the highest `salary`, one per line, best first. Ties in salary are broken by
`name` in ascending alphabetical order. Each line has exactly this format (no extra output, no trailing spaces):

    <rank>. <name> (<dept>) - $<salary with thousands separators>

For example: `1. alice (eng) - $123,000`. The script must read `/app/data.csv` at run time (it will be run
against other CSV files with the same header), and take no arguments.
