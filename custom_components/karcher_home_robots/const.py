# SPDX-License-Identifier: MIT
"""Constants for the Kärcher Home Robots integration."""

from __future__ import annotations

DOMAIN = "karcher_home_robots"

POLL_INTERVAL_SECONDS = 30

# work_mode values grouped by derived HA vacuum state.
# Source: doc/PROTOCOL.md §6, traffic capture 2026-03-28.
WORK_MODE_CLEANING: frozenset[int] = frozenset({1, 7, 25, 30, 36, 81})
WORK_MODE_GO_HOME: frozenset[int] = frozenset({5, 10, 11, 12, 21, 26, 32, 38, 47})
WORK_MODE_PAUSE: frozenset[int] = frozenset({4, 9, 27, 31, 37, 82})
# 2 is manual drive (set_direction); the app closes its remote screen when work_mode != 2.
WORK_MODE_IDLE: frozenset[int] = frozenset({0, 2, 14, 23, 29, 35, 40, 85})

# work_mode values whose active task is an area (zone) clean, across its
# lifecycle: 30=cleaning, 31=paused, 32=returning, 35=idle. The robot encodes
# (clean-family, lifecycle) in work_mode; this is the zone family, matching the
# app's IotBase.getCleanMode == 6 (APK v1.4.32). Pause/resume of a zone clean
# must route through set_zone_clean, so the entity reads the live work_mode to
# decide — exactly as the app does — rather than tracking local state.
WORK_MODE_ZONE_CLEAN: frozenset[int] = frozenset({30, 31, 32, 35})

# Manual drive (service.set_direction "direction") values.
# Device-verified on an RCV5 2026-08-23 by publishing each value and observing
# the robot: 1/2/3/4 drive it, every other value tried in -2..10 is inert.
# Each publish is a single nudge, not a latched heading — the app repeats the
# publish while the on-screen arrow is held. See doc/PROTOCOL.md §17.
DIRECTION_FORWARD = 1
DIRECTION_LEFT = 2
DIRECTION_RIGHT = 3
DIRECTION_BACKWARD = 4

# Cleaning mode (prop.set "mode") values.
# Source: doc/PROTOCOL.md §5, traffic capture 2026-03-29.
CLEANING_MODE_VACUUM = 0
CLEANING_MODE_VACUUM_AND_MOP = 1
CLEANING_MODE_MOP = 2
CLEANING_MODE_VALUES: frozenset[int] = frozenset(
    {CLEANING_MODE_VACUUM, CLEANING_MODE_VACUUM_AND_MOP, CLEANING_MODE_MOP}
)

# Water level (prop.set "water") values: 0=low, 1=medium, 2=high.
WATER_LEVEL_VALUES: frozenset[int] = frozenset({0, 1, 2})

# Suction power / fan-speed level → "wind" value (doc/PROTOCOL.md §5).
# Shared by the vacuum fan_speed control and the per-room power select — the
# label strings match strings.json entity.vacuum.vacuum...fan_speed.state.
POWER_SILENT = "silent"
POWER_STANDARD = "standard"
POWER_MEDIUM = "medium"
POWER_TURBO = "turbo"

POWER_TO_WIND: dict[str, int] = {
    POWER_SILENT: 0,
    POWER_STANDARD: 1,
    POWER_MEDIUM: 2,
    POWER_TURBO: 3,
}
WIND_TO_POWER: dict[int, str] = {v: k for k, v in POWER_TO_WIND.items()}

# Fault code → translation slug mapping.
# Source: doc/PROTOCOL.md §6, RobotError.java + RobotFaultCode.java (APK v1.4.32, 2026-06-01),
# plus the codes the app handles only as int literals with string-table text (§6, §15.4).
FAULT_CODE_DESCRIPTIONS: dict[int, str] = {
    0: "none",
    100: "hw_driver",
    500: "lidar_timeout",
    501: "wheel_lifted",
    502: "low_battery_start",
    503: "dust_box_missing",
    504: "geomagnetic_fault",
    505: "start_from_dock_failed",
    506: "follow_ir_exception",
    507: "relocalization_failed",
    508: "slope_start_failed",
    509: "cliff_ir_fault",
    510: "bumper_fault",
    511: "return_to_dock_failed",
    512: "place_on_dock",
    513: "navigation_failed",
    514: "escape_stuck_failed",
    515: "dock_clip_exception",
    516: "battery_temperature_fault",
    517: "system_upgrading",
    518: "waiting_for_charge",
    519: "main_brush_stalled",
    520: "side_brush_stalled",
    521: "water_box_missing",
    522: "mop_missing",
    523: "dust_box_full",
    524: "power_switch_off",
    525: "water_tank_empty",
    526: "mop_dirty",
    527: "dust_box_full_alt",
    529: "water_tank_mop_plate_missing",
    530: "battery_temp_abnormal",
    531: "battery_temp_normal",
    533: "standby_timeout_off",
    534: "low_battery_off",
    550: "battery_temp_abnormal",
    551: "battery_temp_normal",
    559: "map_create_failed_obstacles",
    560: "side_brush_abnormal",
    561: "vision_sensor_abnormal",
    562: "edge_ir_sensor_abnormal",
    563: "dust_box_removed",
    564: "two_in_one_tank_removed",
    565: "laser_sensor_obscured",
    566: "water_tank_removed",
    567: "brush_overcurrent",
    568: "left_wheel_abnormal",
    569: "right_wheel_abnormal",
    570: "main_brush_abnormal",
    572: "in_restricted_area",
    573: "fan_abnormal",
    574: "lidar_stuck",
    581: "station_clean_water_empty",
    582: "station_dirty_water_full",
    583: "station_fresh_tank_missing",
    584: "station_dirty_tank_missing",
    585: "station_dirty_filter_missing",
    586: "station_dirty_water_full",
    587: "station_disconnected",
    588: "on_carpet",
    589: "position_failed_recreate_map",
    # Emptying station (doc/PROTOCOL.md §15.4; RCV 5, issue #247).
    590: "emptying_failed_cover_filter",
    591: "emptying_failed_filter_bag",
    592: "emptying_filter_cleaning",
    593: "emptying_failed_cover_open",
    594: "emptying_failed_bag_missing",
    595: "emptying_failed_robot_position",
    596: "emptying_failed_robot_position",
    604: "emptying_already_started",
    611: "position_failed_recreate_map",
    612: "position_failed_map_changed",
    645: "roller_missing",
    646: "roller_abnormal",
    700: "roller_blocked",
    # Wash station tanks (Indoor Robots app 1.0.5 DeviceFault; RVM 4, issue #209).
    711: "station_fresh_water_tank",
    712: "station_dirty_water_tank",
    2000: "dust_box_full_2000",
    2001: "left_brush_blocked",
    2002: "right_brush_blocked",
    2003: "no_power_plan_disabled",
    2007: "cleaning_interrupted",
    2008: "cleaning_complete",
    2009: "scheduled_clean_complete",
    2010: "tof_abnormal",
    2012: "areas_unreachable",
    2013: "not_started_from_station",
    2014: "carpet_detection_abnormal",
    2015: "self_cleaning_try_later",
    2017: "map_create_failed_station_moved",
    2100: "return_to_dock_interrupted",
    2101: "charging_interrupted",
    2102: "returning_to_dock",
    2103: "state_changing",
    2104: "user_return_to_dock",
    2105: "charging_complete",
    2106: "charging_wait_interrupted",
    2107: "scheduled_clean_in_progress",
    2108: "relocalizing",
    2109: "repeat_cleaning",
    2110: "self_checking",
    2111: "creating_map",
    2112: "creating_map",
    2114: "dust_box_clean_reminder",
    2118: "cleaning_three_times",
    4002: "map_error",
}

# Lifecycle status codes the app excludes from its error dialog (shown in a status
# text widget instead). Source: ControlMainActivity.java isStatusNoThisFault(),
# APK v1.4.32 — verified exhaustively, this is the complete exclusion set.
NON_ERROR_FAULT_CODES: frozenset[int] = frozenset(
    {2100, 2101, 2102, 2103, 2104, 2105, 2106, 2107, 2108, 2109, 2110, 2111, 2112, 2118}
)
