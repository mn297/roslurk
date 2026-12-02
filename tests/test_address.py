import pytest

from roslurk.address import Address, format_address, parse_address, zenoh_router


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
    "text", ["tcp:1", "abc", "233", "-1", "77:", "77:lo,", "dds:", "", "dds:77:lo:x"]
)
def test_f102_parse_invalid(text):
    with pytest.raises(ValueError) as info:
        parse_address(text)
    assert f"'{text}'" in str(info.value)
    if text == "tcp:1":
        assert str(info.value) == "bad address 'tcp:1': unknown transport 'tcp'; use dds or zenoh"


def test_f103_format_round_trip():
    bare, two = Address("dds", 77, ()), Address("dds", 77, ("lo", "eno1"))
    assert format_address(bare) == "dds:77"
    assert format_address(two) == "dds:77:lo,eno1"
    assert parse_address(format_address(bare)) == bare
    assert parse_address(format_address(two)) == two


ZENOH_VALID = [
    ("zenoh:73", Address("zenoh", 73, ()), ("127.0.0.1", 7447)),
    ("zenoh:80:robot-pc", Address("zenoh", 80, ("robot-pc",)), ("robot-pc", 7447)),
    ("zenoh:80:10.0.0.5:7448", Address("zenoh", 80, ("10.0.0.5:7448",)), ("10.0.0.5", 7448)),
]
# Other spellings of a router of ZENOH_VALID: each parses to that one address.
ZENOH_SPELLINGS = [
    ("zenoh:73:127.0.0.1", Address("zenoh", 73, ())),
    ("zenoh:73:127.0.0.1:7447", Address("zenoh", 73, ())),
    ("zenoh:73:127.0.0.1:07447", Address("zenoh", 73, ())),
    ("zenoh:80:robot-pc:7447", Address("zenoh", 80, ("robot-pc",))),
    ("zenoh:80:10.0.0.5:0007448", Address("zenoh", 80, ("10.0.0.5:7448",))),
]
PORT = "port must be a number from 1 to 65535"
ZENOH_INVALID = [
    ("zenoh:", "domain must be a number from 0 to 232"),
    ("zenoh:233", "domain must be a number from 0 to 232"),
    ("zenoh:80:", "empty router host"),
    ("zenoh:80:a,b", "one router only"),
    ("zenoh:80:ro_bot", "router host may hold letters, digits, '.' and '-' only"),
    ("zenoh:80:robot-pc:0", PORT),
    ("zenoh:80:robot-pc:65536", PORT),
    ("zenoh:80:robot-pc:x", PORT),
    ("zenoh:80:robot-pc:7447:1", "too many ':' parts"),
    ("zenoh:80:::1", "too many ':' parts"),
]


@pytest.mark.parametrize("text, expected, router", ZENOH_VALID)
def test_f1100_zenoh_addresses_parse_and_name_their_router(text, expected, router):
    assert parse_address(text) == expected
    assert zenoh_router(expected) == router


@pytest.mark.parametrize("text, reason", ZENOH_INVALID)
def test_f1100_each_invalid_zenoh_text_raises_with_its_reason(text, reason):
    with pytest.raises(ValueError) as info:
        parse_address(text)
    assert str(info.value) == f"bad address '{text}': {reason}"


@pytest.mark.parametrize("text, expected", ZENOH_SPELLINGS)
def test_f1100_each_spelling_of_one_router_reads_as_one_address(text, expected):
    assert parse_address(text) == expected


@pytest.mark.parametrize("text, address, _", ZENOH_VALID)
def test_f1101_zenoh_addresses_print_as_they_were_read(text, address, _):
    assert format_address(address) == text
    assert parse_address(format_address(address)) == address


ZEROS = "0" * 5000  # more digits than Python reads into an integer


@pytest.mark.parametrize("text, expected", [
    (ZEROS + "77", Address("dds", 77, ())),
    (f"zenoh:{ZEROS}80", Address("zenoh", 80, ())),
    (f"zenoh:80:robot-pc:{ZEROS}7448", Address("zenoh", 80, ("robot-pc:7448",))),
])
def test_f1132_a_number_with_leading_zeros_reads_by_its_value(text, expected):
    assert parse_address(text) == expected


@pytest.mark.parametrize("text, reason", [
    (ZEROS + "233", "domain must be a number from 0 to 232"),
    (f"zenoh:80:robot-pc:{ZEROS}65536", PORT),
    (f"zenoh:80:robot-pc:{ZEROS}", PORT),
])
def test_f1132_a_long_number_out_of_range_gives_the_address_reason(text, reason):
    with pytest.raises(ValueError) as info:
        parse_address(text)
    assert str(info.value) == f"bad address '{text[:200]}': {reason}"
