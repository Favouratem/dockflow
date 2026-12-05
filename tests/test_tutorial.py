"""The guided tutorial: every step can be completed, and the shift ends graded."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402
import pytest  # noqa: E402

from dockflow.ui.app import App  # noqa: E402
from dockflow.ui.states.menu import MenuState  # noqa: E402
from dockflow.ui.states.paused import PausedState  # noqa: E402
from dockflow.ui.states.results import ResultsState  # noqa: E402
from dockflow.ui.states.tutorial import STEPS, TutorialState, wrap  # noqa: E402


@pytest.fixture
def app(tmp_path):
    application = App(user_dir=tmp_path)
    yield application
    application.shutdown()


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="")


def click(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)


def start(app):
    menu = MenuState(app)
    app.change_state(menu)
    menu.handle_event(key(pygame.K_t))
    assert isinstance(app.state, TutorialState)
    return app.state


def complete_step(t):
    """Do what the current step asks, the way a player would."""
    index, step, r = t.step_index, t.step, t.renderer
    if step.done is None:
        t.handle_event(key(pygame.K_RETURN))
    elif step.title == "The shift clock":
        t.handle_event(key(pygame.K_2))
    elif step.title == "Docking a truck":
        t.handle_event(click(r.yard_card(0).center))
        t.handle_event(click(r.inbound_slot(t.sim.inbound_doors[0]).center))
    elif step.title == "The forklift rule":
        while t.step_index == index:
            t.handle_event(key(pygame.K_d))
    elif step.title == "Directing a forklift":
        t.handle_event(click(r.cell_rect(t.sim.forklifts[0].position).center))
        t.handle_event(click(r.outbound_slot(t.sim.outbound_doors[1]).center))
    elif step.title == "Freeing a forklift":
        t.handle_event(key(pygame.K_f))
    elif step.title == "The charging station":
        t.handle_event(click(r.cell_rect(t.sim.forklifts[0].position).center))
        t.handle_event(click(r.cell_rect(t.sim.charger_cell).center))
    elif step.title == "Breakdowns":
        t.handle_event(click(r.cell_rect(t.broken_forklift.position).center))
        t.handle_event(click(r.cell_rect(t.sim.charger_cell).center))
    elif step.title == "Jammed doors":
        t.handle_event(click(r.inbound_slot(t.jammed_door).center))
    elif step.title == "The market station":
        t.handle_event(click(r.cell_rect(t.sim.market_cell).center))
        app = t.app
        app.state.handle_event(key(pygame.K_3))  # long-life batteries
        app.state.handle_event(key(pygame.K_m))
        assert app.state is t
    elif step.title == "Automatic doors":
        t.handle_event(key(pygame.K_a))
    for _ in range(3000):
        if t.step_index != index:
            return
        t.update()
    raise AssertionError(f"step {step.title!r} never completed")


def test_every_step_can_be_completed_and_drawn(app):
    t = start(app)
    for _ in STEPS:
        t.draw(app.screen)
        complete_step(t)
    assert not t.active and "finish the shift" in t.message
    t.draw(app.screen)


def test_reading_steps_freeze_the_clock_and_doing_steps_run_it(app):
    t = start(app)
    assert not STEPS[0].runs
    for _ in range(50):
        t.update()
    assert t.sim.now == 0
    t.handle_event(key(pygame.K_RETURN))  # welcome -> clock
    t.handle_event(key(pygame.K_2))  # clock -> yard, which runs
    t.update()
    assert t.sim.now > 0


def test_enter_does_not_skip_a_step_that_needs_an_action(app):
    t = start(app)
    t.handle_event(key(pygame.K_RETURN))
    assert STEPS[t.step_index].title == "The shift clock"
    t.handle_event(key(pygame.K_RETURN))
    assert STEPS[t.step_index].title == "The shift clock"


def test_next_button_and_tab_skip(app):
    t = start(app)
    t.handle_event(click(t.next_button.rect.center))
    assert t.step_index == 1
    t.handle_event(key(pygame.K_TAB))
    assert not t.active


def test_tutorial_shift_ends_graded_and_not_in_high_scores(app):
    t = start(app)
    t.handle_event(key(pygame.K_TAB))
    t.sim.auto_doors = True
    while app.state is t:
        t.update()
    results = app.state
    assert isinstance(results, ResultsState)
    assert results.grade is not None and not results.record
    assert app.highscores.entries == []
    results.draw(app.screen)


def test_restart_and_pause_keep_the_tutorial(app):
    t = start(app)
    t.handle_event(key(pygame.K_RETURN))
    t.handle_event(key(pygame.K_r))
    fresh = app.state
    assert isinstance(fresh, TutorialState) and fresh is not t and fresh.step_index == 0
    fresh.handle_event(key(pygame.K_p))
    assert isinstance(app.state, PausedState)
    app.state.handle_event(key(pygame.K_r))
    assert isinstance(app.state, TutorialState)


def test_wrap_respects_width_and_newlines():
    pygame.font.init()
    lines = wrap("one two three four five six seven\nnew line", 22, 80)
    assert "new line" in lines and len(lines) > 2
