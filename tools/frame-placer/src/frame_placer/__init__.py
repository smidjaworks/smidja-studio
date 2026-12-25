"""Frames cut to a box of one size, each at a place of its own."""

from .errors import PlaceError
from .folder import Manifest, load_frames, place_folder
from .place import MAX_SIDE, PlaceInfo, PlaceSettings, place_set, place_settings

__all__ = [
    "MAX_SIDE",
    "Manifest",
    "PlaceError",
    "PlaceInfo",
    "PlaceSettings",
    "load_frames",
    "place_folder",
    "place_set",
    "place_settings",
]
