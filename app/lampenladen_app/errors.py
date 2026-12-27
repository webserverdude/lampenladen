"""API errors and input helpers."""

from flask import request


class ApiError(Exception):
    """Returned as {"error": code}. The frontend translates the code."""

    def __init__(self, code, status=400):
        super().__init__(code)
        self.code = code
        self.status = status


def json_body():
    # Requiring JSON also blocks cross-site form posts.
    data = request.get_json(silent=True) if request.is_json else None
    if not isinstance(data, dict):
        raise ApiError("invalid_request")
    return data


def text_field(data, name, maximum=200, required=True):
    value = data.get(name, "")
    if not isinstance(value, str) or len(value) > maximum:
        raise ApiError(f"invalid_{name}")
    value = value.strip()
    if required and not value:
        raise ApiError(f"invalid_{name}")
    return value
