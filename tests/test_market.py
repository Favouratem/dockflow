"""The market station: turbo motors, extra forklifts and long-life batteries."""

import os
from dataclasses import replace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402
import pytest  # noqa: E402

from dockflow.config import ScenarioConfig  # noqa: E402
from dockflow.core.entities import Forklift, ForkliftState  # noqa: E402
from dockflow.core.layout import TerminalLayout  # noqa: E402
from dockflow.core.market import BATTERY, FORKLIFT, SPEED  # noqa: E402
from dockflow.core.simulation import Simulation  # noqa: E402
from dockflow.persistence.logger import MemoryLogger  # noqa: E402
from dockflow.ui.app import App  # noqa: E402
from dockflow.ui.states.market import MarketState  # noqa: E402
from dockflow.ui.states.playing import PlayingState  # noqa: E402


def _sim(events=True, credits=1000):
    sim = Simulation(replace(ScenarioConfig(seed=6), events_enabled=events), logger=MemoryLogger())
    sim.random_events = False
    sim.credits = credits
    return sim


# ------------------------------------------------------------------ driving speed


@pytest.mark.parametrize(("speed", "seconds"), [(100, 10), (120, 9), (150, 7)])
def test_speed_sets_the_seconds_to_drive_ten_cells(speed, seconds):
    forklift = Forklift(0, (0, 0), speed_pct=speed)
    forklift.path = [(x, 0) for x in range(1, 11)]
    ticks = 1
    while not forklift.advance():
        ticks += 1
    assert ticks == seconds and forklift.position == (10, 0)
    assert forklift.cells_travelled == 10 and forklift.move_credit == 0


def test_turbo_speeds_up_every_forklift_including_new_ones():
    sim = _sim()
    assert sim.buy(SPEED)
    assert all(f.speed_pct == 120 for f in sim.forklifts)
    assert sim.buy(FORKLIFT)
    assert sim.forklifts[-1].speed_pct == 120
    assert not sim.buy(SPEED)  # one per shift


def test_turbo_delivers_more_in_the_same_time():
    plain, turbo = _sim(), _sim()
    turbo.buy(SPEED)
    for sim in (plain, turbo):
        for _ in range(3 * 3600):
            sim.step()
    assert turbo.kpi.loaded > plain.kpi.loaded

    def cells_per_busy_s(sim):
        return sum(f.cells_travelled for f in sim.forklifts) / sim.kpi.forklift_busy_s

    assert cells_per_busy_s(turbo) > cells_per_busy_s(plain)


# ------------------------------------------------------------------ extra forklifts


def test_extra_forklifts_join_and_work_up_to_the_limit():
    sim = _sim()
    fleet = len(sim.forklifts)
    assert sim.buy(FORKLIFT) and sim.buy(FORKLIFT)
    assert not sim.buy(FORKLIFT)  # max_extra_forklifts = 2
    assert len(sim.forklifts) == fleet + 2 == sim.kpi.forklifts
    assert [f.id for f in sim.forklifts] == list(range(fleet + 2))
    new = sim.forklifts[-1]
    assert new.battery_s == sim.battery_capacity_s
    for _ in range(3 * 3600):
        sim.step()
    assert new.busy_s > 0 and new.cells_travelled > 0
    assert sim.live_kpis()["utilisation_pct"] <= 100
    assert [e for e in sim.logger.events if e["event"] == "FORKLIFT_BOUGHT"]


# ------------------------------------------------------------------ batteries


def test_long_life_batteries_raise_capacity_and_charge():
    sim = _sim()
    before = [f.battery_s for f in sim.forklifts]
    capacity = sim.battery_capacity_s
    assert sim.buy(BATTERY)
    assert sim.battery_capacity_s == capacity * 1.5
    extra = capacity * 0.5
    assert [f.battery_s for f in sim.forklifts] == [b + extra for b in before]
    flat = sim.forklifts[0]
    flat.battery_s = 0
    flat.state = ForkliftState.CHARGING
    while flat.state is ForkliftState.CHARGING:
        sim.step()
    assert flat.battery_s == sim.battery_capacity_s


# ------------------------------------------------------------------ paying


def test_buying_costs_credits_and_refuses_when_short_or_off():
    sim = _sim(credits=59)
    assert not sim.can_buy(SPEED) and not sim.buy(SPEED)
    sim.credits = 60
    assert sim.buy(SPEED) and sim.credits == 0 and sim.credits_spent == 60
    assert "Turbo motors" in sim.notices[-1]
    off = _sim(events=False)
    assert not off.buy(BATTERY) and off.upgrades[BATTERY] == 0


def test_prices_and_limits_come_from_the_config():
    sim = Simulation(
        replace(ScenarioConfig(), events_enabled=True, extra_forklift_cost=7, max_extra_forklifts=1)
    )
    item = next(i for i in sim.market() if i.key == FORKLIFT)
    assert (item.price, item.limit) == (7, 1)
    with pytest.raises(ValueError, match="speed_upgrade_cost"):
        ScenarioConfig(speed_upgrade_cost=-5)


def test_layout_market_cell():
    rows = ["##I####", "#F.C.M#", "#S....#", "##O####"]
    layout = TerminalLayout.from_rows(rows)
    assert layout.market_cell == (5, 1)
    assert TerminalLayout.from_rows(layout.to_rows()).market_cell == (5, 1)
    default = TerminalLayout.from_rows([r.replace("M", ".") for r in rows])
    assert default.market_cell == (5, 2)  # bottom-right free floor cell
    with pytest.raises(ValueError, match="at most one market"):
        TerminalLayout.from_rows(["##I####", "#FMCM.#", "#S....#", "##O####"])
    generated = TerminalLayout(4, 4, 24)
    assert "M" not in "".join(generated.to_rows())  # default spot is not written


# ------------------------------------------------------------------ the market screen


@pytest.fixture
def app(tmp_path):
    application = App(user_dir=tmp_path)
    yield application
    application.shutdown()


def key(k):
    return pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode="")


def click(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)


def _playing(app, events=True):
    state = PlayingState(app, "normal", "greedy", "edd", seed=2, write_log=False, events=events)
    state.sim.random_events = False
    app.change_state(state)
    return state


def test_m_key_and_tile_open_the_market_and_the_clock_stops(app):
    play = _playing(app)
    play.handle_event(key(pygame.K_m))
    market = app.state
    assert isinstance(market, MarketState)
    now = play.sim.now
    for _ in range(10):
        app.state.update()
    assert play.sim.now == now
    market.draw(app.screen)
    market.handle_event(key(pygame.K_ESCAPE))
    assert app.state is play
    play.handle_event(click(play.renderer.cell_rect(play.sim.market_cell).center))
    assert isinstance(app.state, MarketState)


def test_market_needs_events(app):
    play = _playing(app, events=False)
    play.handle_event(key(pygame.K_m))
    assert app.state is play and "random events" in play.message


def test_buying_with_keys_and_buttons(app):
    play = _playing(app)
    play.handle_event(key(pygame.K_m))
    market = app.state
    market.handle_event(key(pygame.K_1))
    assert "costs 60 credits" in market.message and play.sim.upgrades[SPEED] == 0
    play.sim.credits = 400
    market.handle_event(key(pygame.K_1))
    assert play.sim.upgrades[SPEED] == 1 and market.message == "Bought: Turbo motors"
    market.handle_event(key(pygame.K_1))
    assert "sold out" in market.message
    market.handle_event(click(market.buttons[1].rect.center))
    market.handle_event(click(market.buttons[2].rect.center))
    assert play.sim.upgrades == {SPEED: 1, FORKLIFT: 1, BATTERY: 1}
    assert play.sim.credits == 400 - 60 - 100 - 50
    market.draw(app.screen)
    market.handle_event(click(market.close_button.rect.center))
    assert app.state is play and play.message == "Bought: Long-life batteries"
    play.draw(app.screen)


def test_shutdown_from_the_market_closes_the_shift(tmp_path):
    application = App(user_dir=tmp_path)
    play = PlayingState(application, "easy", "fcfs", "fifo", seed=1, events=True)
    application.change_state(play)
    play.handle_event(key(pygame.K_m))
    application.shutdown()
    assert play._closed
