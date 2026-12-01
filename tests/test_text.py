from roslurk.model import Endpoint, Snapshot, Source, Topic
from roslurk.query import Selection, index
from roslurk.text import list_text


def test_f115_node_list_cuts_after_three():
    def end(i, node):
        return Endpoint(f"e{i}", "p", node, "std_msgs/msg/String", "reliable", "volatile")

    pubs = tuple(end(i, f"/n{i}") for i in range(5)) + (end(9, None),)
    topics = (Topic("/t", ("std_msgs/msg/String",), pubs, ()),)
    graph = index(Snapshot(1, Source("fake", None), (), (), topics, (), ()))
    text = list_text(Selection((), topics, (), ()), graph)
    assert text.splitlines()[-1].endswith("  /n0, /n1, /n2 (+3) -> -")
