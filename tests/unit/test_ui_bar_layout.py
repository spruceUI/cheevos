from cheevos.ui.pyui.bar_layout import HINTS_LEFT, HintSize, Metrics, hint_width, place

SPACE = 5
GAP = 3 * SPACE  # PyUI's gap between hints


def measure(value: str) -> int:
    return 10 * len(value)


def fit(value: str, room: int) -> str:
    if measure(value) <= room:
        return value
    return value[: max(room // 10 - 1, 0)] + "…"


def metrics(
    *, left: int = HINTS_LEFT, right: int = 560, limit: int = 630, icon: int = 24
) -> Metrics:
    return Metrics(left=left, right=right, limit=limit, space=SPACE, icon=icon)


OPEN = HintSize(26, 40)  # "[A] Open"
BACK = HintSize(26, 40)  # "[B] Back"
SYNC = HintSize(60, 40)  # "[START] Sync"


def test_hint_width_matches_pyui():
    # icon, a space, label, then three spaces before the next hint
    assert hint_width(OPEN, SPACE) == 26 + SPACE + 40 + GAP
    assert hint_width(HintSize(0, 80), SPACE) == 80 + GAP  # "L1: Shift", no icon
    assert hint_width(HintSize(26, 0), SPACE) == 26 + GAP


def test_status_follows_the_hints():
    placed = place("Synced", hints=[OPEN, BACK, SYNC], metrics=metrics(), fit=fit)
    assert placed.hints == 3
    end = HINTS_LEFT + sum(hint_width(hint, SPACE) for hint in (OPEN, BACK, SYNC))
    assert placed.icon_x == end
    assert placed.text_x == end + 24 + SPACE
    assert placed.text == "Synced"


def test_status_alone_starts_at_the_left():
    placed = place("Offline", hints=[], metrics=metrics(left=150), fit=fit)
    assert (placed.hints, placed.icon_x, placed.text_x) == (0, 150, 150 + 24 + SPACE)


def test_text_shortens_before_hints_go():
    placed = place("x" * 40, hints=[OPEN, BACK], metrics=metrics(icon=0), fit=fit)
    assert placed.hints == 2
    assert placed.icon_x is None
    assert placed.text.endswith("…")
    assert placed.text_x + measure(placed.text) <= 560


def test_trailing_hints_go_when_the_status_icon_has_no_room():
    end_of_two = HINTS_LEFT + 2 * hint_width(OPEN, SPACE)
    placed = place(
        "Synced", hints=[OPEN, BACK, SYNC], metrics=metrics(right=end_of_two + 30), fit=fit
    )
    assert placed.hints == 2
    assert placed.icon_x == end_of_two
    assert placed.text == ""  # only the icon fits after A and B


def test_kept_hints_give_way_only_to_the_index_text():
    end_of_three = HINTS_LEFT + 2 * hint_width(OPEN, SPACE) + hint_width(SYNC, SPACE)
    tight = metrics(right=end_of_three + 10)  # no room for the status icon after Start
    hints = [OPEN, BACK, SYNC]
    assert place("Synced", hints=hints, metrics=tight, fit=fit).hints == 2
    kept = place("Synced", hints=hints, metrics=tight, fit=fit, keep=3)
    assert (kept.hints, kept.icon_x, kept.text) == (3, None, "")


def test_hints_never_run_into_the_index_text():
    # Without a status, the last hint's own gap may reach past the limit, but not its label.
    end_of_two = HINTS_LEFT + 2 * hint_width(OPEN, SPACE)
    tight = metrics(right=end_of_two - GAP, icon=0)
    assert place("", hints=[OPEN, BACK], metrics=tight, fit=fit).hints == 2
    tighter = metrics(right=end_of_two - GAP - 1, icon=0)
    assert place("", hints=[OPEN, BACK], metrics=tighter, fit=fit).hints == 1


def test_hints_pyui_would_leave_out_go_too():
    # PyUI counts the gap after the last hint against its own limit, and keeps two regardless.
    hints = [OPEN, BACK, SYNC]
    end_of_three = HINTS_LEFT + 2 * hint_width(OPEN, SPACE) + hint_width(SYNC, SPACE)
    roomy = metrics(right=end_of_three, limit=end_of_three, icon=0)
    assert place("", hints=hints, metrics=roomy, fit=fit).hints == 3
    # The third label still clears ``right``, but its gap passes PyUI's limit: PyUI drops it.
    pyui_drops = metrics(right=end_of_three, limit=end_of_three - 1, icon=0)
    assert place("", hints=hints, metrics=pyui_drops, fit=fit).hints == 2
    assert place("", hints=hints[:2], metrics=metrics(limit=0, icon=0), fit=fit).hints == 2


def test_no_room_at_all():
    placed = place("Synced", hints=[OPEN], metrics=metrics(left=550, right=560), fit=fit)
    assert (placed.hints, placed.icon_x, placed.text) == (0, None, "")


def test_nothing_to_show():
    placed = place("", hints=[], metrics=metrics(icon=0), fit=fit)
    assert (placed.hints, placed.icon_x, placed.text) == (0, None, "")
