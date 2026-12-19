from datetime import datetime, timezone

from monitor import ALIVE, MISSING, UNKNOWN, classify, evaluate, key

NIGHT = datetime(2026, 12, 19, 1, tzinfo=timezone.utc)   # before heartbeat hour
ACCS = ["alpha", "beta"]


def st(a, b):
    return {"alpha": a, "beta": b}


def test_classify_real_titles():
    assert classify("natgeo", "National Geographic (@natgeo) • Instagram photos and videos") == ALIVE
    assert classify("x", "Profile isn't available • Instagram") == MISSING
    assert classify("x", "Instagram", "Sorry, this page isn't available.") == MISSING
    assert classify("x", "Instagram") == MISSING                      # plain-HTTP missing page
    assert classify("natgeo", "National Geographic (&#064;natgeo) • Instagram") == ALIVE  # raw HTML
    assert classify("x", "Instagram", url="https://www.instagram.com/accounts/login/") == UNKNOWN
    assert classify("x", "Login • Instagram") == UNKNOWN
    assert classify("natgeo", "Someone (@natgeo2) • Instagram") == UNKNOWN  # no false alive


def test_ban_alert_after_two_misses_then_recovery():
    s = {}
    assert evaluate(s, ACCS, st(ALIVE, ALIVE), NIGHT) == []
    assert evaluate(s, ACCS, st(ALIVE, MISSING), NIGHT) == []          # 1st miss: quiet
    m = evaluate(s, ACCS, st(ALIVE, MISSING), NIGHT)
    assert len(m) == 1 and "@beta" in m[0] and "BANNED" in m[0]       # 2nd miss: alert
    assert evaluate(s, ACCS, st(ALIVE, MISSING), NIGHT) == []          # no repeat spam
    later = datetime(2026, 12, 19, 2, 45, tzinfo=timezone.utc)
    m = evaluate(s, ACCS, st(ALIVE, ALIVE), later)
    assert len(m) == 1 and "UNBANNED" in m[0] and "@beta" in m[0] and "1h 45m" in m[0]
    assert "down_since" not in s["accounts"][key("beta")]


def test_unknown_never_counts_as_ban():
    s = {}
    evaluate(s, ACCS, st(ALIVE, MISSING), NIGHT)
    evaluate(s, ACCS, st(ALIVE, UNKNOWN), NIGHT)
    assert s["accounts"][key("beta")]["fails"] == 1


def test_blocked_runs_are_not_bans():
    s = {}
    assert evaluate(s, ACCS, None, NIGHT) == []
    assert evaluate(s, ACCS, st(UNKNOWN, UNKNOWN), NIGHT) == []
    assert "NOT being checked" in evaluate(s, ACCS, st(MISSING, MISSING), NIGHT)[0]
    assert s["accounts"] == {}
    assert "working again" in evaluate(s, ACCS, st(ALIVE, ALIVE), NIGHT)[0]


def test_state_hides_usernames():
    s = {}
    evaluate(s, ACCS, st(ALIVE, ALIVE), NIGHT)
    assert "alpha" not in str(s) and "beta" not in str(s)


def test_daily_report_counts_unconfirmed_missing():
    s = {}
    day = datetime(2026, 12, 19, 5, tzinfo=timezone.utc)
    m = evaluate(s, ACCS, st(ALIVE, MISSING), day)[0]   # 1st miss, not yet "banned"
    assert "1/2 accounts live" in m and "@beta not found" in m


def test_daily_heartbeat_once():
    s = {}
    day = datetime(2026, 12, 19, 5, tzinfo=timezone.utc)
    assert "2/2 accounts live" in evaluate(s, ACCS, st(ALIVE, ALIVE), day)[0]
    assert evaluate(s, ACCS, st(ALIVE, ALIVE), day) == []


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            print("ok", n)
