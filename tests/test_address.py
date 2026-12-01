import pytest

from roslurk.address import Address, format_address, parse_address


@pytest.mark.parametrize(
    "text, expected",
    [
        ("77", Address("dds", 77, ())),
        ("77:lo", Address("dds", 77, ("lo",))),
        ("dds:77", Address("dds", 77, ())),
        ("dds:77:lo,eno1", Address("dds", 77, ("lo", "eno1"))),
        ("77:lo,lo", Address("dds", 77, ("lo",))),
        ("0:192.168.123.222", Address("dds", 0, ("192.168.123.222",))),
    ],
)
def test_f101_parse_valid(text, expected):
    assert parse_address(text) == expected


@pytest.mark.parametrize(
    "text", ["zenoh:73", "tcp:1", "abc", "233", "-1", "77:", "77:lo,", "dds:", "", "dds:77:lo:x"]
)
def test_f102_parse_invalid(text):
    with pytest.raises(ValueError) as info:
        parse_address(text)
    assert f"'{text}'" in str(info.value)
    if text == "zenoh:73":
        assert str(info.value) == "bad address 'zenoh:73': zenoh is not supported yet"


def test_f103_format_round_trip():
    bare, two = Address("dds", 77, ()), Address("dds", 77, ("lo", "eno1"))
    assert format_address(bare) == "dds:77"
    assert format_address(two) == "dds:77:lo,eno1"
    assert parse_address(format_address(bare)) == bare
    assert parse_address(format_address(two)) == two
