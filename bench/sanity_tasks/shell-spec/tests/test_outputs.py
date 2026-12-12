import os, stat
EXPECTED = 'total_requests=240\nerrors_5xx=29\nunique_ips=12\ntop_path=/api/users\n'

def mode(p):
    return stat.S_IMODE(os.stat(p).st_mode)

def test_tree():
    for p, d, m in [("/app/site", 1, 0o755), ("/app/site/bin", 1, 0o755), ("/app/site/bin/run.sh", 0, 0o750),
                    ("/app/site/conf", 1, 0o700), ("/app/site/conf/app.conf", 0, 0o640), ("/app/site/logs", 1, 0o770)]:
        assert os.path.exists(p), p
        assert os.path.isdir(p) == bool(d), p
        assert mode(p) == m, (p, oct(mode(p)))

def test_contents():
    assert open("/app/site/bin/run.sh").read() == "#!/bin/sh\necho ready\n"
    assert open("/app/site/conf/app.conf").read() == "port=8080\n"
    assert os.listdir("/app/site/logs") == []

def test_out():
    assert open("/app/out.txt").read() == EXPECTED
