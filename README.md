# SSL packet proto

Protobuf definitions for SSL infrastructure and SPbUnited team packets.

## Build

Install the Protobuf compiler with its standard `google/protobuf/*.proto`
headers. The repository does not ship copies of those files. Use a compiler
compatible with the Python runtime selected by `requirements.txt`; the
verified version is `protoc 3.21.12` with Python `protobuf 5.29.6`.

From the repository root:

```bash
make init
make build
```

On macOS, if Homebrew's default `protoc` is newer and `protobuf@21` is
installed, select it for generation:

```bash
PATH="$(brew --prefix protobuf@21)/bin:$PATH" make build
```

The build produces Python modules and type stubs in `protopy/` and C++
sources in `protocpp/`. Use the matching Protobuf C++ headers and library
when compiling the generated C++ sources.

## Strategy commands

Send `RobotCommand` with `robot_control_type = ACTION` and an
[`ActionWithActuators`](proto/spbunited/robot/control.proto) payload.
The payload carries the selected [action](proto/spbunited/robot/action.proto),
capacitor target voltage in volts (zero disables charging), and the
dribbler setting (0–15). Strategy still plans obstacle-aware `GoToPoint`
routes on the PC; there is no `GoToPoint` action on the wire.
For direct velocity commands, use the existing `SPEED_CONTROL` packet.
Individual actions carry no kicker voltage or dribbler setting; set both
on `ActionWithActuators`.

For ricochet, choose either a final heading to hold or a point to aim the
outgoing ball at. The receive position and chip flag are optional.
The receiver must check that the command payload, both action oneofs, and
the ricochet target are set as appropriate. Reject an unknown or missing
action rather than treating it as `Stop`. Coordinates in the action use
millimetres, linear velocities use mm/s, and angles use radians.

```python
from protopy.spbunited.robot import action_pb2 as actions
from protopy.spbunited.robot import control_pb2 as control

command = control.RobotCommand(
    robot_id=1,
    robot_control_type=control.ACTION,
    action_with_actuators=control.ActionWithActuators(
        action=actions.Action(
            strategy_action=actions.StrategyActions(
                ricochet=actions.StrategyActions.Ricochet(
                    target_angle=0.0,
                    receive_pos=actions.Vec2(x=1500, y=500),
                )
            )
        ),
        kicker_voltage=0,
        dribbler_setting=0,
    ),
)
packet = command.SerializeToString()
assert control.RobotCommand.FromString(packet) == command
```

The top-level `RICOCHET` and `CATCH_BALL` controls are retired. Their
wire numbers are reserved, so old packets cannot be confused with the
new action payload. Update the sender and receiver together before using
the new format.

Run the manual protocol checks after generation:

```bash
venv/bin/python -m tests.check_action_protocol -v
```
