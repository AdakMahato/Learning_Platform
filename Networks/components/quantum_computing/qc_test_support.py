"""Test helpers shared by the Quantum Computing tests (not imported by the app)."""


def place_order(at, key, order):
    """Drive the ordering control the way a learner does: remove any earlier arrangement, then choose the next card and press Place; repeat."""
    while key in at.session_state and at.session_state[key]:
        at.radio(key=key + "_sel").set_value(at.session_state[key][0]).run()
        next(b for b in at.button if b.key == key + "_remove").click().run()
    for c in order:
        at.radio(key=key + "_next").set_value(c).run()
        next(b for b in at.button if b.key == key + "_place").click().run()
    return at
