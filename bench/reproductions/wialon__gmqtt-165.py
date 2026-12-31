"""Parsing an MQTT v5 property list must take time linear in its length."""

import gc
import logging
import struct
import time

import gmqtt
from gmqtt.mqtt.utils import pack_variable_byte_integer

USER_PROPERTY = b"\x26\x00\x01k\x00\x01v"


def _best_time(handler, raw, packets):
    """Best CPU time of two runs, to filter out scheduling noise."""
    timings = []
    for _ in range(2):
        start = time.process_time()
        for _ in range(packets):
            handler._handle_publish_packet(0x30, raw)
        timings.append(time.process_time() - start)
    return min(timings)


def _publish(count):
    props = USER_PROPERTY * count
    return (
        struct.pack("!H", 1) + b"t"
        + bytes(pack_variable_byte_integer(len(props))) + props
        + b"payload"
    )


def test_user_property_parsing_time_is_linear(caplog):
    """The same number of properties is parsed as many small lists and as one
    big list. With a linear parser both cost about the same, whatever the speed
    of the machine; copying the remainder per property makes the latter blow up.
    """
    caplog.set_level(logging.WARNING, logger="gmqtt")  # DEBUG dumps whole packets
    client = gmqtt.Client("many-user-properties")
    handler = client._package_handler
    received = []
    client.on_message = lambda c, topic, payload, qos, properties: received.append(
        (payload, len(properties["user_property"]))
    )

    small, packets = 1000, 48
    large = small * packets

    gc_was_enabled = gc.isenabled()
    gc.disable()
    try:
        split = _best_time(handler, _publish(small), packets)
        single = _best_time(handler, _publish(large), 1)
    finally:
        if gc_was_enabled:
            gc.enable()

    assert received == [(b"payload", small)] * (2 * packets) + [(b"payload", large)] * 2
    assert single < split * 5, (
        f"{large} user properties took {single:.3f}s in one packet but "
        f"{split:.3f}s spread over {packets} packets"
    )
