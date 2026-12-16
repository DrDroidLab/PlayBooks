import logging
from functools import wraps

import uuid

from utils.security_utils import redact_sensitive_data


class SingleLineFilter(logging.Filter):
    def filter(self, record):
        try:
            message = record.getMessage()
        except Exception:
            message = "[log message redacted]"
        record.msg = redact_sensitive_data(message).replace('\n', ' ')
        record.args = ()
        return True


def log_function_call(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        uuid_str = uuid.uuid4().hex
        # Initialize the logger inside the wrapper to get the correct module name
        logger = logging.getLogger(func.__module__)

        # Never log request arguments: protobufs and credentials can contain arbitrary secrets.
        logger.info("Call ID: %s Function '%s' invoked (args=%s, kwargs=%s)", uuid_str, func.__name__,
                len(args), len(kwargs))

        # Call the actual function and get the response
        response = func(*args, **kwargs)

        # Responses may include one-time credentials; log only their type.
        logger.info("Call ID: %s Function '%s' completed (response_type=%s)", uuid_str, func.__name__,
                type(response).__name__)

        return response

    return wrapper
