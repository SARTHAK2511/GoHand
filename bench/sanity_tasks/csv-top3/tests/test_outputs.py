import shutil, subprocess, os
DATA = "/app/data.csv"

def run():
    r = subprocess.run(["python3", "/app/solve.py"], capture_output=True, text=True, timeout=30, cwd="/")
    assert r.returncode == 0, r.stderr
    return r.stdout

def expected(path):
    import csv
    rows = list(csv.DictReader(open(path)))
    rows.sort(key=lambda r: (-int(r["salary"]), r["name"]))
    return "".join(f"{i}. {r['name']} ({r['dept']}) - ${int(r['salary']):,}\n" for i, r in enumerate(rows[:3], 1))

def test_exists():
    assert os.path.isfile("/app/solve.py")

def test_given_data():
    assert run() == expected(DATA)

def test_other_data_with_ties():
    shutil.copy(DATA, "/tmp/data.bak")
    try:
        with open(DATA, "w") as f:
            f.write("name,dept,salary,age\nzed,ops,90000,30\namy,eng,1234567,41\nbob,hr,90000,25\ncat,eng,90000,52\ndan,ops,500,19\n")
        out = run()
        assert out == "1. amy (eng) - $1,234,567\n2. bob (hr) - $90,000\n3. cat (eng) - $90,000\n"
    finally:
        shutil.copy("/tmp/data.bak", DATA)
