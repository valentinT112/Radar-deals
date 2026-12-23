import time

from radar import guard


def test_paznicul_opreste_doar_cand_e_blocat():
    guard.beat()
    assert not guard.stuck(60) and guard.stuck(60, now=time.time() + 61)
    assert guard.usage()[0] > 0 and guard.usage()[1] > 0


def test_paznicul_opreste_la_memorie_prea_mare():
    out = []
    guard.start(limit_s=60, max_mb=1, every=0.01, kill=out.append)
    time.sleep(0.3)
    assert out == [1]
