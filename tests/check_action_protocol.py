"""Manual smoke checks: make build && python -m tests.check_action_protocol."""
import unittest

from protopy.spbunited.robot import action_pb2 as actions
from protopy.spbunited.robot import control_pb2 as control
from protopy.ssl.api import ssl_gc_api_pb2


class ActionProtocolTests(unittest.TestCase):
    def round_trip(self, action):
        command = control.RobotCommand(
            robot_id=0,
            robot_control_type=control.ACTION,
            action_with_actuators=control.ActionWithActuators(
                action=action, kicker_voltage=0, dribbler_setting=12
            ),
        )
        self.assertTrue(command.IsInitialized())
        parsed = control.RobotCommand.FromString(command.SerializeToString())
        self.assertEqual(parsed.WhichOneof("control"), "action_with_actuators")
        self.assertEqual(parsed, command)
        return parsed.action_with_actuators.action

    def test_ricochet_heading_or_point(self):
        heading = actions.StrategyActions.Ricochet(target_angle=0)
        self.assertEqual(heading.WhichOneof("target"), "target_angle")
        self.assertFalse(heading.HasField("receive_pos"))
        self.assertFalse(heading.is_upper)
        shot = actions.StrategyActions.Ricochet(
            target_point=actions.Vec2(x=1500, y=750),
            receive_pos=actions.Vec2(x=0, y=25),
            is_upper=True,
        )
        for ricochet in (heading, shot):
            with self.subTest(target=ricochet.WhichOneof("target")):
                parsed = self.round_trip(
                    actions.Action(strategy_action=actions.StrategyActions(ricochet=ricochet))
                )
                self.assertEqual(parsed.strategy_action.WhichOneof("action"), "ricochet")
                self.assertEqual(parsed.strategy_action.ricochet, ricochet)

    def test_catch_ball_can_hold_zero_heading(self):
        payload = actions.StrategyActions.CatchBall(target_angle=0)
        parsed = self.round_trip(
            actions.Action(strategy_action=actions.StrategyActions(catch_ball=payload))
        )
        self.assertTrue(parsed.strategy_action.catch_ball.HasField("target_angle"))

    def test_retired_controls_are_not_an_action(self):
        # Old RICOCHET (tag 10) and CATCH_BALL (tag 12) are length-delimited.
        for mode, field_key in ((7, 0x52), (8, 0x62), (10, 0x72)):
            old_bytes = bytes((0x08, 0, 0x10, mode, field_key, 0))
            parsed = control.RobotCommand.FromString(old_bytes)
            self.assertIsNone(parsed.WhichOneof("control"))
        legacy = control.RobotCommand(
            robot_id=0, robot_control_type=control.GLOBAL_COORDINATES,
            global_coordinates=control.GlobalCoordinates(x=1, y=2, angle=0),
        )
        parsed = control.RobotCommand.FromString(legacy.SerializeToString())
        self.assertEqual(parsed.WhichOneof("control"), "global_coordinates")

    def test_excludes_deferred_and_pc_only_actions(self):
        self.assertNotIn("composed", actions.Action.DESCRIPTOR.fields_by_name)
        self.assertNotIn("dumb_action", actions.Action.DESCRIPTOR.fields_by_name)
        self.assertNotIn("go_to_point", actions.Actions.DESCRIPTOR.fields_by_name)
        self.assertNotIn("ricochet_pose", actions.StrategyActions.DESCRIPTOR.fields_by_name)
        self.assertNotIn("velocity", actions.Actions.DESCRIPTOR.fields_by_name)
        self.assertIsNone(actions.Actions.FromString(bytes((0x2A, 0))).WhichOneof("action"))

    def test_action_schema_has_no_actuator_settings(self):
        def check(descriptor):
            for field in descriptor.fields:
                self.assertNotIn("voltage", field.name, field.full_name)
                self.assertNotIn("dribbler", field.name, field.full_name)
            for nested in descriptor.nested_types:
                check(nested)

        for descriptor in actions.DESCRIPTOR.message_types_by_name.values():
            check(descriptor)
        self.assertEqual(
            set(control.ActionWithActuators.DESCRIPTOR.fields_by_name),
            {"action", "kicker_voltage", "dribbler_setting"},
        )

    def test_speed_control_is_still_available(self):
        command = control.RobotCommand(
            robot_id=1,
            robot_control_type=control.SPEED_CONTROL,
            speed_control=control.SpeedControl(vel_x=0.25, vel_y=0, angular_velocity=0),
        )
        parsed = control.RobotCommand.FromString(command.SerializeToString())
        self.assertEqual(parsed.WhichOneof("control"), "speed_control")
        self.assertEqual(parsed, command)

    def test_ssl_well_known_types_use_runtime_package(self):
        dep = ssl_gc_api_pb2.DESCRIPTOR.dependencies
        self.assertIn("google/protobuf/duration.proto", [item.name for item in dep])


if __name__ == "__main__":
    unittest.main()
