import pytest

from lerobot.rollout.hardware_gate import send_action_checked_with_approval


class FakeRobot:
    """纯软件模拟对象，不连接硬件。"""

    def __init__(self):
        self.sent_actions = []

    def send_action_checked(self, action):
        self.sent_actions.append(action)
        return action


def test_dispatch_is_rejected_without_approval(monkeypatch):
    monkeypatch.delenv("SO101_HARDWARE_APPROVED", raising=False)
    robot = FakeRobot()
    action = {"joint_1": 0.0}

    with pytest.raises(RuntimeError, match="hardware dispatch disabled"):
        send_action_checked_with_approval(robot, action)

    assert robot.sent_actions == []


def test_approved_dispatch_uses_checked_send_action(monkeypatch):
    monkeypatch.setenv("SO101_HARDWARE_APPROVED", "1")
    robot = FakeRobot()
    action = {"joint_1": 0.0}

    result = send_action_checked_with_approval(robot, action)

    assert result == action
    assert robot.sent_actions == [action]


def test_identified_entrypoints_use_authorization_gate():
    """Verify production entrypoints use the unified checked wrapper."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]

    checks = {
        "src/lerobot/scripts/lerobot_teleoperate.py": [
            "safe_robot = ThreadSafeRobot(robot)",
            "robot=safe_robot",
            "robot.send_action(robot_action_to_send)",
        ],
        "src/lerobot/scripts/lerobot_record.py": [
            "safe_robot = ThreadSafeRobot(robot)",
            "robot=safe_robot",
            "robot.send_action(robot_action_to_send)",
        ],
        "src/lerobot/scripts/lerobot_replay.py": [
            "safe_robot = ThreadSafeRobot(robot)",
            "safe_robot.send_action(processed_action)",
        ],
        "src/lerobot/scripts/lerobot_find_joint_limits.py": [
            "safe_robot = ThreadSafeRobot(robot)",
            "safe_robot.send_action(action)",
        ],
        "src/lerobot/teleoperators/keyboard/teleop_keyboard.py": [
            "send_action_checked_with_approval(robot, action)",
        ],
        "src/lerobot/rollout/robot_wrapper.py": [
            "send_action_checked_with_approval(",
            "def send_action_checked(self, action):",
        ],
        "src/lerobot/rollout/hardware_gate.py": [
            'environ.get("SO101_HARDWARE_APPROVED") != "1"',
            "return dispatch(action)",
        ],
    }

    for filename, expected_items in checks.items():
        text = (root / filename).read_text(encoding="utf-8")

        for expected in expected_items:
            assert expected in text, (
                f"安全链路检查失败：{filename}\n"
                f"缺少：{expected}"
            )

    print("PASS: all seven safety source checks")



def test_action_interpolator_performs_no_robot_dispatch():
    import ast
    from pathlib import Path

    source = (
        Path(__file__).resolve().parents[1]
        / "src/lerobot/utils/action_interpolator.py"
    ).read_text(encoding="utf-8")

    tree = ast.parse(source)

    forbidden = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in {"send_action", "send_action_checked"}
    ]

    assert not forbidden
