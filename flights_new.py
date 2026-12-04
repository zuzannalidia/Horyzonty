"""Compatibility entry point for the separately supplied flight script."""

from flights import add_flight, sync_flights

if __name__ == "__main__":
    sync_flights()
