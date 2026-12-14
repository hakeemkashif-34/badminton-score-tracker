"""The match record (a dict) to the Match protobuf message, and back."""

from google.protobuf.json_format import MessageToDict, ParseDict

from badminton_tracker.protos import match_history_pb2, match_pb2


def match_to_proto(match):
    return ParseDict(match, match_pb2.Match(), ignore_unknown_fields=True)


def _to_dict(message):
    return MessageToDict(message, preserving_proto_field_name=True, always_print_fields_with_no_presence=True)


def match_from_proto(message):
    match = _to_dict(message)
    for rally in match["rallies"]:
        rally["x_m"] = float(rally["x_m"])
        rally["y_m"] = float(rally["y_m"])
    return match


def summary_from_proto(message):
    return _to_dict(message)


def summary_message(**fields):
    return match_history_pb2.MatchSummary(**fields)
