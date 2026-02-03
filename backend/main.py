from __future__ import annotations

import asyncio
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, List

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel


@dataclass
class LabState:
    level: int = 42
    pump_on: bool = False
    alarm: bool = False
    unauthorized_writer: bool = False
    objectives: Dict[str, bool] = field(
        default_factory=lambda: {
            "discover_plc": False,
            "identify_variable": False,
            "trigger_unauthorized": False,
            "observe_unsafe": False,
            "explain_detection": False,
        }
    )


class ActionRequest(BaseModel):
    command: str


class EventRecord(BaseModel):
    ts: float
    event_type: str
    message: str


app = FastAPI()
state = LabState()
state_lock = asyncio.Lock()
EVENT_WINDOW_SECONDS = 60
EVENTS: Deque[EventRecord] = deque(maxlen=300)


app.mount("/static", StaticFiles(directory="static"), name="static")


def _push_event(event_type: str, message: str) -> None:
    EVENTS.append(EventRecord(ts=time.time(), event_type=event_type, message=message))


def _status_snapshot() -> Dict[str, object]:
    return {
        "level": state.level,
        "pump_on": state.pump_on,
        "alarm": state.alarm,
        "unauthorized_writer": state.unauthorized_writer,
        "objectives": state.objectives,
    }


async def _simulation_loop() -> None:
    last_alarm = state.alarm
    last_pump = state.pump_on
    while True:
        async with state_lock:
            if state.pump_on:
                state.level = min(100, state.level + 2)
            else:
                state.level = max(0, state.level - 1)

            if state.level > 80 and state.pump_on:
                state.alarm = True
            else:
                state.alarm = False

            if state.pump_on != last_pump:
                _push_event(
                    "PLC_STATE_CHANGE",
                    "Pump turned ON" if state.pump_on else "Pump turned OFF",
                )
                last_pump = state.pump_on

            if state.alarm != last_alarm:
                _push_event(
                    "ALARM",
                    "Safety rule violated" if state.alarm else "Alarm cleared",
                )
                last_alarm = state.alarm

            if state.alarm and state.level > 80:
                state.objectives["observe_unsafe"] = True
        await asyncio.sleep(1)


@app.on_event("startup")
async def startup_event() -> None:
    _push_event("READ", "Lab initialized")
    asyncio.create_task(_simulation_loop())


@app.get("/")
async def root() -> FileResponse:
    return FileResponse("static/index.html")


@app.get("/state")
async def get_state() -> Dict[str, object]:
    async with state_lock:
        return _status_snapshot()


@app.get("/events")
async def get_events() -> List[EventRecord]:
    cutoff = time.time() - EVENT_WINDOW_SECONDS
    return [event for event in EVENTS if event.ts >= cutoff]


@app.post("/action")
async def run_action(action: ActionRequest) -> Dict[str, object]:
    command = action.command.strip().lower()
    output_lines: List[str] = []

    async with state_lock:
        if not command or command == "help":
            output_lines.extend(
                [
                    "Available commands:",
                    "status, scan, recon, attack start, reset",
                ]
            )
            _push_event("READ", "Help requested")
        elif command == "status":
            output_lines.extend(
                [
                    f"Pump: {'ON' if state.pump_on else 'OFF'}",
                    f"Level: {state.level}%",
                    f"Alarm: {'ACTIVE' if state.alarm else 'CLEAR'}",
                ]
            )
            if state.alarm and state.unauthorized_writer:
                state.objectives["explain_detection"] = True
                output_lines.append("Detection signal: unauthorized writer + safety alarm")
            _push_event("READ", "Status read")
        elif command == "scan":
            output_lines.extend(
                [
                    "10.10.0.12  PLC  Modbus/TCP 502",
                    "10.10.0.20  SCADA HTTP 80",
                ]
            )
            state.objectives["discover_plc"] = True
            _push_event("READ", "Service scan")
        elif command == "recon":
            output_lines.extend(
                [
                    "Target: Pump control coil",
                    "Target: Alarm status flag",
                ]
            )
            state.objectives["identify_variable"] = True
            _push_event("READ", "Recon targets")
        elif command == "attack start":
            state.pump_on = True
            state.unauthorized_writer = True
            state.objectives["trigger_unauthorized"] = True
            output_lines.append("Unauthorized write issued: PUMP=ON")
            _push_event("WRITE", "Unauthorized write to pump control")
        elif command == "reset":
            state.level = 42
            state.pump_on = False
            state.alarm = False
            state.unauthorized_writer = False
            state.objectives = {
                "discover_plc": False,
                "identify_variable": False,
                "trigger_unauthorized": False,
                "observe_unsafe": False,
                "explain_detection": False,
            }
            output_lines.append("Lab reset to baseline")
            _push_event("PLC_STATE_CHANGE", "Lab reset")
        else:
            output_lines.append("Unknown command. Type 'help'.")

    return {"output": output_lines, "state": _status_snapshot()}
