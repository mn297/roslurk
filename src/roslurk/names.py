"""Translate DDS topic and type names into the ROS names a `ros2` user sees."""

TOPIC = "topic"
REQUEST = "request"
REPLY = "reply"
FEEDBACK = "feedback"
DDS_ONLY = "dds"


def classify_topic(dds_name: str) -> tuple[str, str | None]:
    """Return the kind of a DDS topic and its ROS name, or `(DDS_ONLY, None)` for a plain DDS topic."""
    if dds_name.startswith("rt/"):
        return TOPIC, dds_name[2:]
    if dds_name.startswith("rq/") and dds_name.endswith("Request"):
        return REQUEST, dds_name[2 : -len("Request")]
    if dds_name.startswith("rr/") and dds_name.endswith("Reply"):
        return REPLY, dds_name[2 : -len("Reply")]
    return DDS_ONLY, None


def dds_topic(ros_name: str) -> str:
    """Turn the ROS topic name `/chatter` into its DDS name `rt/chatter`, which `classify_topic` reads back."""
    return "rt" + ros_name


_KIND_SUFFIX = {REQUEST: "_Request", REPLY: "_Response", FEEDBACK: "_FeedbackMessage"}


def ros_type(dds_type: str, kind: str = TOPIC) -> str:
    """Turn `std_msgs::msg::dds_::String_` into `std_msgs/msg/String`, cutting the suffix that `kind` adds."""
    name = dds_type.replace("::dds_::", "::").removesuffix("_").replace("::", "/")
    return name.removesuffix(_KIND_SUFFIX.get(kind, ""))


def dds_type(ros_type_name: str) -> str:
    """Turn `std_msgs/msg/String` into the DDS spelling `std_msgs::msg::dds_::String_`."""
    *package, last = ros_type_name.split("/")
    return "::".join([*package, "dds_", last]) + "_"
