import logging

_FMT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def configure_logging(level: str = "INFO") -> None:
    """Idempotent; safe under Streamlit reruns. Never log secrets or image contents."""
    root = logging.getLogger("vehicleiq")
    if not root.handlers:
        h = logging.StreamHandler(); h.setFormatter(logging.Formatter(_FMT)); root.addHandler(h); root.propagate = False
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
