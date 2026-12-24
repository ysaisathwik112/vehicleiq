class VehicleIQError(Exception):
    """Base class. `user_message` is safe to display; str(exc) is for logs."""
    user_message = "Something went wrong."

    def __init__(self, message: str | None = None):
        super().__init__(message or self.user_message)
        if message:
            self.user_message = message


class ValidationError(VehicleIQError):
    user_message = "The provided input is not valid."


class ConfigError(VehicleIQError):
    user_message = "The application is misconfigured."


class ModelUnavailableError(VehicleIQError):
    user_message = "No model is configured for this operation."
