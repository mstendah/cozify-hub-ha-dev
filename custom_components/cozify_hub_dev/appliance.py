"""Appliance signals: ground truth for appliance learning in Cozify HAN.

The user picks hub devices that each drive one appliance (a measuring plug in front of
the dishwasher, the relay of the sauna heater, a thermostat that runs an electric radiator).
For each of them this module decides whether the appliance is running and announces every
start and stop on the Home Assistant bus as ``cozify_hub_dev_appliance``. The Cozify HAN
integration can use those events to name the steps it sees in the whole-house meter data.

Everything stays local: nothing is written to the hub and nothing leaves Home Assistant.
The event payload is a small, versioned contract (``schema``), see docs/HAN_INTERFACE.md.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from homeassistant.core import HomeAssistant

from .const import APPLIANCE_SCHEMA_VERSION, EVENT_APPLIANCE

# Measured loads: on at or above POWER_ON_W, off below POWER_OFF_W (hysteresis keeps
# standby flicker from producing events).
POWER_ON_W = 15.0
POWER_OFF_W = 5.0
# A hub report this recent is used as the event time (more exact than the poll time).
MAX_REPORT_AGE_S = 30.0

SOURCE_POWER = "power"
SOURCE_SWITCH = "switch"
SOURCE_HEATING = "heating_demand"


def _now() -> float:
    return time.time()


def signal_source(caps: set[str], state: dict[str, Any]) -> str | None:
    """How a device tells that its appliance runs, or None if it cannot."""
    if "ACTIVE_POWER" in caps:
        return SOURCE_POWER
    if "CONTROL_TEMPERATURE" in caps and "AIRCON" not in caps and "heatingDemand" in state:
        return SOURCE_HEATING
    if "ON_OFF" in caps:
        return SOURCE_SWITCH
    return None


# Not offered as appliances: whole-house/multi-phase meters (such as Cozify HAN) measure
# everything at once, and lights are below what the meter-side learning can see.
METER_CAPS = {"PHASE_P", "PHASE_I", "PHASE_U"}
LIGHT_CAPS = {"CONTROL_LIGHT", "BRIGHTNESS", "COLOR_HS", "COLOR_TEMP"}
SOURCE_LABELS = {SOURCE_POWER: "measures power", SOURCE_SWITCH: "on/off", SOURCE_HEATING: "heating demand"}


def eligible_devices(devices: dict[str, dict[str, Any]]) -> dict[str, str]:
    """Device id -> label for every hub device that can stand for one appliance."""
    out: dict[str, str] = {}
    for dev_id, dev in devices.items():
        caps = set((dev.get("capabilities") or {}).get("values", []))
        name = (dev.get("name") or "").strip()
        if not name or name == "?" or caps & METER_CAPS or caps & LIGHT_CAPS or dev.get("type") == "LIGHT":
            continue
        source = signal_source(caps, dev.get("state") or {})
        if source is None:
            continue
        out[dev_id] = f"{name} ({SOURCE_LABELS[source]})"
    return dict(sorted(out.items(), key=lambda kv: kv[1].lower()))


@dataclass
class ApplianceState:
    source: str
    running: bool | None = None
    since: float | None = None
    last_ts: float | None = None
    last_power: float | None = None
    energy_wh: float = 0.0
    peak_w: float = 0.0
    last_run: dict[str, Any] = field(default_factory=dict)


class ApplianceTracker:
    """Decides running/stopped per selected device and fires bus events on changes."""

    def __init__(self, hass: HomeAssistant, hub_id: str, device_ids: list[str]) -> None:
        self.hass = hass
        self.hub_id = hub_id
        self.device_ids = list(dict.fromkeys(device_ids))
        self.states: dict[str, ApplianceState] = {}
        self.entity_ids: dict[str, str] = {}

    def is_running(self, device_id: str) -> bool | None:
        st = self.states.get(device_id)
        return st.running if st else None

    def update(
        self,
        devices: dict[str, dict[str, Any]],
        room_name: Any = None,
        now: float | None = None,
    ) -> None:
        now = _now() if now is None else now
        for dev_id in self.device_ids:
            dev = devices.get(dev_id)
            if not dev:
                continue
            state = dev.get("state") or {}
            if not state.get("reachable", True):
                continue
            caps = set((dev.get("capabilities") or {}).get("values", []))
            source = signal_source(caps, state)
            if source is None:
                continue
            st = self.states.get(dev_id)
            if st is None or st.source != source:
                st = self.states[dev_id] = ApplianceState(source)
            power = _num(state.get("activePower")) if source == SOURCE_POWER else None

            # Energy of the current run (step function between reports).
            if st.running and st.last_ts is not None and st.last_power is not None:
                st.energy_wh += st.last_power * max(0.0, now - st.last_ts) / 3600.0
            if power is not None:
                st.last_power = power
                if st.running:
                    st.peak_w = max(st.peak_w, power)
            st.last_ts = now

            running = _decide(source, state, power, st.running)
            if running is None or running == st.running:
                continue
            first_sight = st.running is None
            st.running = running
            event_ts = _event_time(state, now)
            if first_sight:
                # Already running/stopped when we started: remember, but do not announce.
                # The start of a run already under way is unknown, so its stop carries no
                # duration or energy (a partial run would be a misleading label).
                st.since = None
                continue
            if running:
                st.since = event_ts
                st.energy_wh = 0.0
                st.peak_w = power or 0.0
                self._fire(dev_id, dev, room_name, "on", event_ts, power_w=power)
            else:
                duration = max(0.0, event_ts - st.since) if st.since else None
                energy = round(st.energy_wh, 1) if source == SOURCE_POWER and st.since else None
                avg = round(st.energy_wh * 3600.0 / duration, 1) if energy and duration else None
                st.last_run = {
                    "last_run_duration_s": round(duration) if duration is not None else None,
                    "last_run_energy_wh": energy,
                    "last_run_avg_power_w": avg,
                    "last_run_peak_power_w": round(st.peak_w, 1) if energy is not None else None,
                }
                self._fire(
                    dev_id, dev, room_name, "off", event_ts,
                    power_w=avg, duration_s=st.last_run["last_run_duration_s"], energy_wh=energy,
                    peak_w=st.last_run["last_run_peak_power_w"],
                )
                st.since = None

    def _fire(
        self, dev_id: str, dev: dict[str, Any], room_name: Any, state: str, ts: float, **extra: Any
    ) -> None:
        payload: dict[str, Any] = {
            "schema": APPLIANCE_SCHEMA_VERSION,
            "hub_id": self.hub_id,
            "device_id": dev_id,
            "entity_id": self.entity_ids.get(dev_id),
            "appliance": dev.get("name") or dev_id,
            "room": room_name(dev) if callable(room_name) else None,
            "source": self.states[dev_id].source,
            "state": state,
            "timestamp": round(ts, 3),
        }
        payload.update({k: v for k, v in extra.items() if v is not None})
        self.hass.bus.async_fire(EVENT_APPLIANCE, payload)


def _num(value: Any) -> float | None:
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


def _decide(source: str, state: dict[str, Any], power: float | None, current: bool | None) -> bool | None:
    if source == SOURCE_POWER:
        if power is None:
            return None
        if power >= POWER_ON_W:
            return True
        if power < POWER_OFF_W:
            return False
        return current if current is not None else False
    if source == SOURCE_HEATING:
        demand = _num(state.get("heatingDemand"))
        return None if demand is None else demand > 0
    value = state.get("isOn")
    return None if value is None else bool(value)


def _event_time(state: dict[str, Any], now: float) -> float:
    seen = _num(state.get("lastSeen"))
    if seen:
        ts = seen / 1000.0
        if 0 <= now - ts <= MAX_REPORT_AGE_S:
            return ts
    return now
