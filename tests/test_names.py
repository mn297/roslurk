import pytest

from roslurk.names import DDS_ONLY, FEEDBACK, REPLY, REQUEST, TOPIC, classify_topic, dds_type, ros_type


@pytest.mark.parametrize(
    "dds_name, expected",
    [
        ("rt/chatter", (TOPIC, "/chatter")),
        ("rq/talker/get_parametersRequest", (REQUEST, "/talker/get_parameters")),
        ("rr/talker/get_parametersReply", (REPLY, "/talker/get_parameters")),
        ("ros_discovery_info", (DDS_ONLY, None)),
    ],
)
def test_f1_classify_topic(dds_name, expected):
    assert classify_topic(dds_name) == expected


@pytest.mark.parametrize(
    "dds, kind, expected",
    [
        ("std_msgs::msg::dds_::String_", TOPIC, "std_msgs/msg/String"),
        ("rcl_interfaces::srv::dds_::GetParameters_Request_", REQUEST, "rcl_interfaces/srv/GetParameters"),
        ("rcl_interfaces::srv::dds_::GetParameters_Response_", REPLY, "rcl_interfaces/srv/GetParameters"),
        ("pkg::action::dds_::Fib_FeedbackMessage_", FEEDBACK, "pkg/action/Fib"),
    ],
)
def test_f2_ros_type(dds, kind, expected):
    assert ros_type(dds, kind) == expected


def test_dds_type_inverts_ros_type():
    assert dds_type("std_msgs/msg/String") == "std_msgs::msg::dds_::String_"
    assert ros_type(dds_type("vision_msgs/msg/Detection2DArray")) == "vision_msgs/msg/Detection2DArray"
