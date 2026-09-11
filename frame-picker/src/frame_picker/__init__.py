"""Thin a folder of frames down to the ones worth keeping."""

from .metrics import FrameStats, dhash, hamming, sharpness, stats_for
from .pick import Pick, pick_frames, write_picks

__all__ = [
    "FrameStats",
    "Pick",
    "dhash",
    "hamming",
    "pick_frames",
    "sharpness",
    "stats_for",
    "write_picks",
]
