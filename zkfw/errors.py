class ZkfwError(Exception):
    """Base class for all zkfw errors."""


class ContainerError(ZkfwError):
    """Malformed ZKSWEV .img container."""


class SquashfsError(ZkfwError):
    """Malformed or unsupported SquashFS payload."""


class FtuError(ZkfwError):
    """Malformed ZKSW .ftu file."""
