# Kärcher Home Robots

A Home Assistant custom integration for Kärcher robot vacuums, built from the
reverse-engineered cloud MQTT protocol. This glossary fixes the words we use for
robot, map, and cleaning concepts so issues, specs, tests, and docs stay
consistent.

It covers human-facing language only. Wire-protocol field names (`work_mode`,
`wind`, `station_act`, `app_segment_clean`, …) and Home Assistant API
identifiers keep their own spelling exactly — an `_Avoid_` entry is about the
words we write in prose, and never licenses renaming a protocol field, an entity
id, or a service. Numbers, payloads, and class names live in `doc/PROTOCOL.md`
and `ARCHITECTURE.md`, not here.

## Robots and models

**Robot**:
One physical Kärcher robot vacuum. In Home Assistant it is a single device that
exposes the full entity set.
_Avoid_: bot, unit, device (when you mean the robot specifically)

**Model profile**:
The per-model record naming a robot model, its support tier, and the few
behaviours that differ from the reference model.
_Avoid_: capability matrix, model config

**Support tier**:
How much evidence we have that a model works — maintainer-verified,
community-verified, expected, or uncertain. An evidence level, not a capability
gate: every model still gets the full entity set.
_Avoid_: support level, capability tier

**RCV 5**:
The reference model the protocol was reverse-engineered and verified against.

## Cleaning

**Clean**:
One cleaning session, from start until the robot docks or is stopped.
_Avoid_: run, job, task, mission

**Cleaning mode**:
Which kind of cleaning the robot does — vacuum, vacuum & mop, or mop. Distinct
from the robot's operational state.
_Avoid_: mode (unqualified), work mode

**Fan speed**:
How hard the robot sucks. "Fan speed" is the Home Assistant label; "suction" is
Kärcher's word — both read fine in prose.
_Avoid_: wind (a wire field, not prose), suction power, strength

**Water level**:
How much water the mop releases — low, medium, or high.
_Avoid_: water flow, wetness

**Room clean**:
Cleaning one or more whole rooms of a saved map.

**Zone clean**:
Cleaning a user-drawn rectangle rather than a whole room.
_Avoid_: spot clean, box clean

**Room preferences**:
Per-room saved settings — cleaning order, fan speed, and water level — and the
choice between standard and customised order.
_Avoid_: room settings, room config

**Pause vs Stop**:
Pause suspends a clean so it can resume where it left off. Stop ends the clean
and returns the robot to idle. Different actions, not synonyms.

## Map and places

**Map**:
A saved floor plan the robot has built. A robot may hold several (multi-map).

**Room**:
One labelled division of a map. This is the canonical word for it.
_Avoid_: segment, zone, area (as a name for a room)

**Zone**:
A user-drawn rectangle for a one-off clean. Not a room.
_Avoid_: area, box

**Pose**:
The robot's position and heading on the map.
_Avoid_: location, coordinates, position (on its own)

**Path**:
The route the robot has travelled during the current clean.
_Avoid_: track, trail

**Virtual wall**:
A line the robot will not cross.
_Avoid_: barrier, boundary

**No-go zone**:
A region the robot will not enter.
_Avoid_: keep-out, forbidden zone, restricted area

**No-mop zone**:
A region where the robot still vacuums but will not mop.

**Area carpet**:
A rug the robot has mapped, drawn as a polygon on the map.
_Avoid_: naming it with "area" alone

A note on "area": keep it for measured floor space — the cleaned-area figure in
m². Don't let "area" drift into a loose synonym for room, zone, or Home
Assistant's own Areas.

## Robot state

**Docked**:
The robot is sitting on its dock. Reported independently of whether it is
charging.
_Avoid_: home, parked

**Fault vs lifecycle notice**:
A fault is a real problem needing attention. A lifecycle notice (the 21xx codes)
is a normal status message the robot emits during ordinary operation — not an
error.
_Avoid_: treating every non-zero code as an error

## Hardware

**Dock**:
The unit the robot returns to and charges on. On models with a suction station
it is also called the **station**, especially for its auto-empty and mop-drying
functions.
_Avoid_: base, charger, home base

**Auto-empty**:
The station emptying the robot's dustbin into its own bag.
_Avoid_: self-empty, auto-dump

**Dustbin**:
The robot's onboard dirt container.
_Avoid_: bin (on its own), dust box

**Water tank**:
The robot's onboard clean-water container for mopping. A suction station adds its
own fresh-water and dirty-water tanks — name those in full; never let "tank"
stand alone.
_Avoid_: water box, reservoir

**Mop cloth**:
The removable mopping pad. "Mopping pad" is the Home Assistant label for its wear
life.
_Avoid_: mop (when you mean the pad specifically), rag

**Consumable**:
A wear part tracked by a life timer — main brush, side brush, filter, or mopping
pad.
_Avoid_: part, wear item

## Connectivity

**Cloud**:
Kärcher's MQTT backend. The integration reaches the robot through it.
_Avoid_: server, backend (unqualified)
