"""Centralized coordinate-space transformations for macOS displays and windows."""

from __future__ import annotations

import math

from .ipc_schema import Bounds, CoordinateSpace


def to_display_points(
    bounds: Bounds,
    display_scale: float,
    origin_x: float = 0.0,
    origin_y: float = 0.0,
    window_origin_x: float = 0.0,
    window_origin_y: float = 0.0,
) -> Bounds:
    """Convert screenshot_pixels, window_relative, or AX/display bounds into global display_points."""
    if bounds.coordinate_space in (
        CoordinateSpace.DISPLAY_POINTS,
        CoordinateSpace.ACCESSIBILITY_COORDINATES,
    ):
        return Bounds(
            x=bounds.x,
            y=bounds.y,
            width=bounds.width,
            height=bounds.height,
            coordinate_space=CoordinateSpace.DISPLAY_POINTS,
        )
    if bounds.coordinate_space == CoordinateSpace.SCREENSHOT_PIXELS:
        return Bounds(
            x=origin_x + (bounds.x / display_scale),
            y=origin_y + (bounds.y / display_scale),
            width=bounds.width / display_scale,
            height=bounds.height / display_scale,
            coordinate_space=CoordinateSpace.DISPLAY_POINTS,
        )
    if bounds.coordinate_space == CoordinateSpace.WINDOW_RELATIVE:
        return Bounds(
            x=window_origin_x + bounds.x,
            y=window_origin_y + bounds.y,
            width=bounds.width,
            height=bounds.height,
            coordinate_space=CoordinateSpace.DISPLAY_POINTS,
        )
    raise ValueError(f"Unsupported coordinate space: {bounds.coordinate_space}")


def display_points_to_screenshot_pixels(
    bounds: Bounds,
    display_scale: float,
    origin_x: float = 0.0,
    origin_y: float = 0.0,
) -> Bounds:
    """Convert global display_points (including negative display origins) to screenshot_pixels."""
    dp = to_display_points(bounds, display_scale, origin_x, origin_y)
    return Bounds(
        x=(dp.x - origin_x) * display_scale,
        y=(dp.y - origin_y) * display_scale,
        width=dp.width * display_scale,
        height=dp.height * display_scale,
        coordinate_space=CoordinateSpace.SCREENSHOT_PIXELS,
    )


def center_point(bounds: Bounds) -> tuple[float, float]:
    return (bounds.x + bounds.width / 2.0, bounds.y + bounds.height / 2.0)


def bounds_drift_distance(a: Bounds, b: Bounds) -> float:
    """Euclidean distance in display_points between centers of two bounds."""
    ax, ay = center_point(a)
    bx, by = center_point(b)
    return math.hypot(ax - bx, ay - by)
