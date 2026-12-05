"""Smoke and behaviour tests of the Pygame interface with SDL's dummy video and audio drivers."""

import csv
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402
import pytest  # noqa: E402

from dockflow.ui.app import App  # noqa: E402
from dockflow.ui.states.menu import MenuState  # noqa: E402
from dockflow.ui.states.paused import PausedState  # noqa: E402
from dockflow.ui.states.playing import PlayingState  # noqa: E402
from dockflow.ui.states.results import ResultsState  # noqa: E402
from dockflow.ui.states.settings import SettingsState  # noqa: E402


@pytest.fixture
def app(tmp_path):
    application = App(user_dir=tmp_path)
    yield application
    application.shutdown()


def key(k, **extra):
    return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="", **extra)


def click(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)


def playing(app, door="manual", rule="fifo", difficulty="normal", seed=5, log=False):
    state = PlayingState(app, difficulty, door, rule, seed=seed, write_log=log)
    app.change_state(state)
    return state


def test_every_state_draws(app):
    play = playing(app)
    play.update()
    states = [
        MenuState(app),
        play,
        PausedState(app, play),
        SettingsState(app),
        ResultsState(app, None),
        ResultsState(app, play.sim.run(), "normal"),
    ]
    for state in states:
        app.change_state(state)
        app.frame()


def test_menu_keys_start_a_shift_with_chosen_options(app):
    menu = MenuState(app)
    app.change_state(menu)
    menu.handle_event(key(pygame.K_DOWN))
    menu.handle_event(key(pygame.K_RIGHT))  # door control: manual -> fcfs
    menu.handle_event(key(pygame.K_RETURN))
    assert isinstance(app.state, PlayingState)
    assert app.state.sim.auto_doors and app.state.sim.door_strategy.name == "fcfs"
    app.state.on_exit()


def test_menu_buttons_open_scores_and_settings(app):
    menu = MenuState(app)
    menu.handle_event(click(menu.buttons[1].rect.center))
    assert isinstance(app.state, ResultsState)
    menu.handle_event(click(menu.buttons[2].rect.center))
    assert isinstance(app.state, SettingsState)


def test_paused_state_runs_zero_steps(app):
    play = playing(app)
    for _ in range(30):
        play.update()
    before = (play.sim.now, play.sim.snapshot(), play.sim.kpi.unloaded)
    play.handle_event(key(pygame.K_p))
    assert isinstance(app.state, PausedState)
    for _ in range(300):
        app.frame()
    assert (play.sim.now, play.sim.snapshot(), play.sim.kpi.unloaded) == before
    app.state.handle_event(key(pygame.K_p))
    assert app.state is play


def test_pause_and_resume_gives_same_kpis_as_unpaused_run(app):
    paused_run = playing(app, door="greedy", seed=9)
    for _ in range(200):
        paused_run.update()
    paused_run.pause()
    for _ in range(100):
        app.frame()
    app.state.resume()
    while not paused_run.sim.finished:
        paused_run.sim.step()
    straight = playing(app, door="greedy", seed=9)
    assert straight.sim.run() == paused_run.sim.results()


def test_focus_loss_pauses(app):
    play = playing(app)
    play.handle_event(pygame.event.Event(pygame.WINDOWFOCUSLOST))
    assert isinstance(app.state, PausedState)


def test_clicking_truck_then_door_docks_it(app):
    play = playing(app, seed=2)
    while not play.sim.yard:
        play.update()
    truck = play.sim.yard[0]
    door = play.sim.inbound_doors[1]
    play.handle_event(click(play.renderer.yard_card(0).center))
    assert play.selected is truck
    play.handle_event(click(play.renderer.inbound_slot(door).center))
    assert play.selected is None
    play.update()
    assert door.truck is truck


def test_clicking_busy_door_is_refused(app):
    play = playing(app, seed=2)
    while len(play.sim.yard) < 2:
        play.update()
    door = play.sim.inbound_doors[0]
    play.sim.request_dock(play.sim.yard[0], door)
    play.sim.step()
    play.handle_event(click(play.renderer.yard_card(0).center))
    play.handle_event(click(play.renderer.inbound_slot(door).center))
    assert "busy" in play.message


def test_clicking_forklift_then_outbound_truck_dedicates_it(app):
    play = playing(app)
    forklift = play.sim.forklifts[0]
    door = play.sim.outbound_doors[2]
    play.handle_event(click(play.renderer.cell_rect(forklift.position).center))
    assert play.selected_forklift is forklift
    play.draw(app.screen)  # outbound trucks highlighted, forklift ringed
    play.handle_event(click(play.renderer.outbound_slot(door).center))
    assert play.sim.forklift_routes == {forklift.id: 2}
    assert play.selected_forklift is None and "R3" in play.message
    play.draw(app.screen)  # route tag on the forklift


def test_clicking_selected_forklift_again_frees_it(app):
    play = playing(app)
    forklift = play.sim.forklifts[1]
    play.sim.assign_forklift(forklift, 0)
    centre = play.renderer.cell_rect(forklift.position).center
    play.handle_event(click(centre))
    play.handle_event(click(centre))
    assert play.sim.forklift_routes == {} and play.selected_forklift is None


def test_f_key_frees_all_forklifts(app):
    play = playing(app)
    for forklift in play.sim.forklifts:
        play.sim.assign_forklift(forklift, 1)
    play.handle_event(key(pygame.K_f))
    assert play.sim.forklift_routes == {}


def test_outbound_click_without_forklift_does_nothing(app):
    play = playing(app)
    play.handle_event(click(play.renderer.outbound_slot(play.sim.outbound_doors[0]).center))
    assert play.sim.forklift_routes == {}


def test_clicking_forklift_then_charger_pays_and_sends_it(app):
    play = playing(app)
    play.events = True
    play.restart()
    play = app.state
    sim, r = play.sim, play.renderer
    forklift = sim.forklifts[0]
    play.handle_event(click(r.cell_rect(forklift.position).center))
    play.handle_event(click(r.cell_rect(sim.charger_cell).center))
    assert "needs 20 credits" in play.message
    sim.credits = 50
    play.handle_event(click(r.cell_rect(forklift.position).center))
    assert "or the charger" in play.message
    play.handle_event(click(r.cell_rect(sim.charger_cell).center))
    assert sim.credits == 30 and forklift.state.name == "TO_CHARGER"
    play.handle_event(click(r.cell_rect(forklift.position).center))
    play.handle_event(click(r.cell_rect(sim.charger_cell).center))
    assert "already charging" in play.message
    play.draw(app.screen)


def test_clicking_a_jammed_door_repairs_it(app):
    play = playing(app)
    play.events = True
    play.restart()
    play = app.state
    sim, r = play.sim, play.renderer
    sim.random_events = False
    door, out = sim.inbound_doors[1], sim.outbound_doors[2]
    sim.jam_door(door, 900)
    sim.jam_door(out, 900)
    play.update()
    assert "jammed" in play.message
    play.draw(app.screen)
    play.handle_event(click(r.inbound_slot(door).center))
    assert door.is_jammed and "costs 25 credits" in play.message
    sim.credits = 60
    play.handle_event(click(r.inbound_slot(door).center))
    play.handle_event(click(r.outbound_slot(out).center))
    assert not door.is_jammed and not out.is_jammed and sim.credits == 10


def test_broken_forklift_selection_points_to_the_charger(app):
    play = playing(app)
    play.events = True
    play.restart()
    play = app.state
    forklift = play.sim.forklifts[2]
    play.sim.break_forklift(forklift)
    play.draw(app.screen)
    play.handle_event(click(play.renderer.cell_rect(forklift.position).center))
    assert play.message.endswith("click the charger")


def test_menu_events_switch_reaches_the_shift(app):
    menu = MenuState(app)
    app.change_state(menu)
    assert menu.selectors[3].value == "on"
    menu.handle_event(key(pygame.K_RETURN))
    assert app.state.sim.config.events_enabled
    menu = MenuState(app, (1, 0, 0, 1))
    app.change_state(menu)
    menu.handle_event(key(pygame.K_RETURN))
    assert not app.state.sim.config.events_enabled
    assert MenuState(app, (1, 0, 0)).selectors[3].value == "on"  # old 3-value choices


def test_keys_change_speed_rule_and_door_mode(app):
    play = playing(app)
    play.handle_event(key(pygame.K_3))
    assert play.speed == 4
    play.handle_event(key(pygame.K_d))
    assert play.sim.dispatch_rule.name == "edd"
    play.handle_event(key(pygame.K_a))
    assert play.sim.auto_doors
    now = play.sim.now
    play.update()
    assert play.sim.now == now + 4 * 2


def test_repeated_restarts_give_identical_fresh_state(app):
    play = playing(app, seed=4)
    first = None
    for _ in range(50):
        for _ in range(5):
            play.update()
        play.handle_event(key(pygame.K_r))
        play = app.state
        play.seed = 4  # restart picks a new seed; compare the structure instead
        state = (play.sim.now, len(play.sim.yard), play.sim.kpi.unloaded, play.speed)
        first = first or state
        assert state == first == (0, 0, 0, app.settings.speed)


def test_shift_end_shows_results_and_saves_high_score(app):
    play = playing(app, difficulty="easy")
    play.speed = 4
    while isinstance(app.state, PlayingState):
        app.state.update()
    assert isinstance(app.state, ResultsState)
    assert app.state.rank == 0
    assert (app.user_dir / "highscores.json").exists()
    app.state.handle_event(key(pygame.K_RETURN))
    assert isinstance(app.state, MenuState)


def test_settings_screen_saves_choices(app):
    settings = SettingsState(app)
    app.change_state(settings)
    settings.handle_event(key(pygame.K_RIGHT))  # sound: on -> off
    settings.handle_event(key(pygame.K_DOWN))
    settings.handle_event(key(pygame.K_DOWN))
    settings.handle_event(key(pygame.K_RIGHT))  # speed 1x -> 2x
    settings.handle_event(key(pygame.K_DOWN))
    for _ in range(6):
        settings.handle_event(key(pygame.K_BACKSPACE))
    settings.handle_event(pygame.event.Event(pygame.TEXTINPUT, text="Ada"))
    settings.handle_event(key(pygame.K_ESCAPE))
    stored = app.settings_store.load()
    assert (stored.sound_enabled, stored.speed, stored.player_name) == (False, 2, "Ada")


@pytest.mark.parametrize("make_state", ["menu", "playing", "paused", "settings", "results"])
def test_quit_event_in_every_state_shuts_down_cleanly(tmp_path, make_state):
    app = App(user_dir=tmp_path)
    play = playing(app, door="fcfs", log=True)
    while play.sim.kpi.unloaded == 0:  # run until the first pallet is unloaded and logged
        play.sim.step()
    states = {
        "menu": lambda: MenuState(app),
        "playing": lambda: play,
        "paused": lambda: PausedState(app, play),
        "settings": lambda: SettingsState(app),
        "results": lambda: ResultsState(app, None),
    }
    app.change_state(states[make_state]())
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    app.run(max_frames=10)
    assert not app.running
    assert (tmp_path / "settings.json").exists()
    play.on_exit()  # the log closes exactly once even if called again
    logs = list((tmp_path / "logs").glob("events_game_*.csv"))
    with logs[0].open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert rows and rows[-1]["event"]


def test_escape_on_menu_quits(tmp_path):
    app = App(user_dir=tmp_path)
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode=""))
    app.run(max_frames=10)
    assert not app.running


def test_keyboard_interrupt_still_shuts_down(tmp_path, monkeypatch):
    app = App(user_dir=tmp_path)

    def interrupt():
        raise KeyboardInterrupt

    monkeypatch.setattr(app, "frame", interrupt)
    app.run()
    assert (tmp_path / "settings.json").exists()
