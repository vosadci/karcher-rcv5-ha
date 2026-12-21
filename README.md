# Kärcher Home Robots — Home Assistant Integration

[![Marketplace](https://img.shields.io/badge/Marketplace-Custom-orange.svg)](https://www.home-assistant.io/integrations/marketplace/)
[![CI](https://github.com/vosadci/karcher-rcv5-ha/actions/workflows/ci.yml/badge.svg)](https://github.com/vosadci/karcher-rcv5-ha/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![HA Version](https://img.shields.io/badge/HA-2026.12.0%2B-blue.svg)](https://www.home-assistant.io/)

Unofficial community-built integration for **Kärcher robot vacuums**. Provides real-time control and state via the same MQTT/REST cloud protocol the official app uses, with optional **Apple Home support via Matter**. The **RCV 5** is the maintainer's own hardware and the reference the protocol was reverse-engineered from; see [Supported Models](#supported-models) for the rest.

> **Not affiliated with or endorsed by Kärcher or 3iRobotix.** May break with cloud-side changes; use at your own risk.

> **Considering buying an RCV5?** Read [doc/READ_BEFORE_BUYING.md](doc/READ_BEFORE_BUYING.md) first.

**Contents:** [Features](#features) · [Supported Models](#supported-models) · [Requirements](#requirements) · [Installation](#installation) · [Configuration](#configuration) · [Entities](#entities) · [Lovelace Card](#lovelace-card) · [Localization](#localization) · [Apple Home](#apple-home-via-matter) · [Live Activities](#live-activities-lock-screen) · [Known Limitations](#known-limitations) · [Known Issues](#known-issues) · [Troubleshooting](#troubleshooting) · [Security](#security) · [Contributing](#contributing)

---

## Features

<table>
<tr>
<td><img src="img/Home_Assistant_Screenshot.jpg" width="280" alt="Home Assistant"></td>
<td><img src="img/Apple_Home_screenshot.jpg" width="280" alt="Apple Home"></td>
</tr>
</table>

| Feature | Home Assistant | Apple Home |
|---|:---:|:---:|
| Start / Pause / Stop | ✓ | ✓ |
| Return to base | ✓ | ✓ |
| Battery level | ✓ | ✓ |
| Charging state | ✓ | ✓ |
| Locate robot | ✓ | ✓ |
| Room selection | ✓ | ✓ |
| Fan speed (Silent / Standard / Medium / Turbo) | ✓ | ✓ |
| Cleaning mode (Vacuum / Vacuum & Mop / Mop) | ✓ | ✓ |
| Mop water level (Low / Medium / High) | ✓ | ✓ |
| Consumable life sensors (brush, filter, mop pad) | ✓ | — |
| Consumable reset buttons | ✓ | — |
| Suction Station auto-empty (status + manual trigger) | ✓ | — |
| Live floor plan map image with room labels | ✓ | — |
| Custom Lovelace card with room-tap UI | ✓ | — |
| Per-room cleaning preferences (mode, fan speed, order, repeat) | ✓ | — |
| Area cleaning | ✓ | — |
| Live Activity on the phone Lock Screen | ✓ | — |
| Per-room progress rings | — | ✓ |
| Localization | ✓ EN · RO · DE · FR · IT · ES · NL | ✓ iOS-native |

---

## Supported Models

The integration talks to the **same 3iRobotix cloud account** used by both the **Kärcher Home Robots** and **Kärcher Indoor Robots** apps. They are different frontends with different supported-model lists, but the cloud device list is shared, so a robot paired through either app can work here.

<!-- BEGIN GENERATED: supported-models -->

| Model | Product ID | Support | Why |
|---|---|---|---|
| **RCV 5** | `1540149850806333440` | ✅ Maintainer-verified | Maintainer's own hardware; the HIL suite runs against it. |
| **RVM 4 Comfort** | `1946123509838999552` | ✅ Community-verified | Community report of working control on this exact product ID. Pairs through the Kärcher Indoor Robots app, same cloud endpoint. |
| **RCV 3** | `1528986273083777024` | ✅ Community-verified | Community report of working control on this exact product ID (GitHub issue #217). |
| **RCF 3** | `1599715149861306368` | ✅ Community-verified | Community report of working control on this exact product ID (GitHub issue #124). |
| **RCV 2** | `1703609713493610496` | 🟡 Expected to work | Shares property-schema template 1483728197182287872 with the RVM 4. |
| **RVC 3** | `1946027907671224320` | 🟡 Expected to work | Shares property-schema template 1483728197182287872 with the RVM 4. |
| **RVC 3 Comfort** | `1946028477060575232` | 🟡 Expected to work | Shares property-schema template 1483728197182287872 with the RVM 4. |
| **RVF 7** | `1950097634462887936` | ⚠️ Uncertain | Own property-schema template 1688471264069652480; adds camera and voice over Agora. |
| **RVF 7 Comfort** | `1950097614355394560` | ✅ Community-verified | Community report of working start/stop/dock control on this exact product ID (GitHub issue #180). |
| **RCV 3 (JP)** | `1670775876502392832` | ⚠️ Uncertain | Known from the vendor app only; absent from the live catalog, so no template. |
| **RCV 5 (JP)** | `1670774796888543232` | ⚠️ Uncertain | Known from the vendor app only; absent from the live catalog, so no template. |

**Every model above gets the full entity set.** The support level says how much evidence we have that it works — it does not withhold features.

- ✅ Maintainer-verified — the maintainer owns this robot and the hardware test suite runs against it.
- ✅ Community-verified — a user reported working control on this exact product ID.
- 🟡 Expected to work — Kärcher's backend puts this model on the same property schema as a verified one, so its properties should behave the same. Untested.
- ⚠️ Uncertain — no shared-schema evidence either way. Setup works and every entity appears; individual values may be wrong.

**A robot that is not listed at all still sets up** and gets the full entity set — it registers under its raw product ID. Home Assistant will show a notice under **Settings → System → Repairs** with that ID; please open an issue quoting it so the model can be added. Models marked uncertain above get a similar notice asking whether they work. Nothing is withheld either way, and both notices disappear once the model is settled.

<!-- END GENERATED: supported-models -->

Every robot on your account sets up independently.

**Adding a model** takes one row in `custom_components/karcher_home_robots/_model_profile.py` — your product ID and "it works for me" are enough. Open an issue with the product ID from your diagnostics download, or a pull request with the row.

---

## Requirements

- **Home Assistant** 2026.12.0 or newer
- **A Kärcher app account** — **Home Robots** or **Indoor Robots**, EU, US, or CN region. Both share one cloud device list, so either works.
- **2.4 GHz Wi-Fi** reachable by the vacuum (the firmware does not support 5 GHz)
- **Apple Home** (optional): [Home Assistant Matter Hub](https://github.com/RiDDiX/home-assistant-matter-hub) v2.0.56 or newer and iOS/tvOS 26 or newer

> Earlier versions of these dependencies may work but have not been tested.

---

## Installation

### Marketplace (recommended)

Home Assistant 2026.11 and newer has HACS built in as the **Marketplace**. It isn't in the Marketplace catalog yet, so add it from its link:

1. Go to **Settings → Marketplace**. Adding a link needs a GitHub connection; the Marketplace asks for one if it has none.
2. In the upper-right corner, select **Add from link**.
3. Enter `vosadci/karcher-rcv5-ha` and select **Add**.
4. Open **Kärcher Home Robots**, select **Install**, then **Install** again.
5. If a repair under **Settings → System → Repairs** asks for a restart, restart Home Assistant.

If you installed it with HACS before 2026.11, there's nothing to do: the Marketplace takes it over and keeps it updated.

### Manual

1. Download or clone this repository.
2. Copy the `custom_components/karcher_home_robots/` folder into your Home Assistant configuration directory:

```bash
cp -r custom_components/karcher_home_robots /config/custom_components/
```

3. Restart Home Assistant.

---

## Configuration

After restarting, go to **Settings → Devices & Services → Add Integration** and search for **Kärcher Home Robots**. The setup wizard has three steps:

| Step | What to enter |
|---|---|
| **Region** | EU, US, or CN — must match the region of your Kärcher app account |
| **Credentials** | Email and password for that account |
| **Device** | Pick your robot from the list (skipped if the account holds only one) |

The integration authenticates, subscribes to MQTT push updates, and creates all entities automatically. No YAML configuration is required.

### Running multiple robots

Each robot requires its own config entry. Run **Add Integration** once per robot. If they share an account, use the same credentials and pick a different device at the last step.

### Reauthentication

Token expiry is handled transparently. A **Reauthentication required** prompt only appears when the password itself is invalid (changed in the app, account locked, etc.). Go to **Settings → Devices & Services → Kärcher Home Robots → Reauthenticate** — region and device selection are preserved.

### Reconfigure

To change the region, email or password without removing the robot, open **Settings → Devices & Services → Kärcher Home Robots**, then choose **⋮ → Reconfigure** on the robot. The new account must hold the same robot. If several robots share one account, the region can only change once the others are removed.

---

## Removal

1. Go to **Settings → Devices & Services → Kärcher Home Robots**.
2. For each robot, open the **⋮** menu and choose **Delete**. This removes its device, entities and repair issues.
3. Remove the integration files: in **Settings → Marketplace**, open the integration and choose **⋮ → Uninstall**; for a manual install, delete `/config/custom_components/karcher_home_robots/`.
4. Remove any Kärcher card from your dashboards, then delete the `/karcher_home_robots/static/karcher-vacuum-card.js` entry under **Settings → Dashboards → ⋮ → Resources**. The integration adds this resource but does not remove it.
5. Restart Home Assistant.

Your robot stays paired to your Kärcher account; the Kärcher app keeps working.

---

## Entities

Each robot is one device — its page in Home Assistant lists every entity with live values. Entity IDs follow `<domain>.<robot>_<suffix>`, using the nickname set in the Kärcher app.

- **Vacuum** — start, pause, stop, dock, locate, fan speed
- **Sensors** — battery, cleaning area and time, current room, robot status, and four consumable lives: main brush, side brush, `hypa` (the filter), mop pad. The current room is filled only while the robot cleans; at the dock it reads unknown.
- **Wash station** — station status (idle, self-cleaning, drying, emptying dust), drying time left, and fresh water / dirty water tank problem sensors. Filled on robots whose station reports them (RVM 4 Comfort); a Suction Station may show idle and emptying dust; unknown on robots without a station.
- **Buttons** — reset each consumable after replacement; trigger a Suction Station empty
- **Binary sensors** — charging, error, connectivity, station attached, emptying, fresh water tank, dirty water tank
- **Selects** — room, cleaning mode, water level
- **Map** — `image.<name>_map`, the live floor plan as a PNG
- **Per room** — `select.<name>_room_<room>_` + `mode`, `power`, `water`, `repeat`, plus `number.<name>_room_<room>_order` and `switch.<name>_room_<room>_custom`. These appear as rooms are discovered.

**Robot status** (`sensor.<name>_robot_status`) reports named fault states — "Dust box full", "LiDAR timeout" — and no fault when idle.

**Room selection.** Rooms are loaded from the robot's stored map at startup. Select a room and press Start to clean only that room; select "All rooms" to clean everything. The selection applies to the next start only — it is consumed when cleaning begins and the entity resets to "All rooms". This keeps `vacuum.start` whole-home for external callers (automations, voice assistants, Apple Home via HAMH). The room list updates automatically whenever the robot builds a new map.

**Mop attachment gating.** Cleaning modes that require the mop (Vacuum & Mop, Mop) are blocked unless the water tank and mop cloth are both physically installed. The water level selector is unavailable in Vacuum-only mode.

**Services.** Three services go beyond the standard `vacuum.*` ones, for automations:

| Service | What it does |
|---|---|
| `karcher_home_robots.set_room_selection` | `room_ids` — the rooms the next Start will clean |
| `karcher_home_robots.set_room_preference` | `room_order` — the order rooms are cleaned in (per-room mode, suction and water level are entities, not this service) |
| `karcher_home_robots.refresh_preferences` | Re-read the per-room settings from the robot |

Each also takes an optional `device_id` to pick a robot when you run more than one.

**Diagnostics.** Go to **Settings → Devices & Services → Kärcher Home Robots → ⋮ → Download diagnostics**. The output is automatically redacted of credentials, tokens, device identifiers, and serial numbers.

---

## Lovelace Card

The integration ships a custom map card — no separate Marketplace install required. The card resource is registered automatically on first startup.

> **YAML resource mode:** If your Lovelace configuration uses `resource_mode: yaml`, add the resource manually: URL `/karcher_home_robots/static/karcher-vacuum-card.js`, type `JavaScript Module`.

### Add to a dashboard

In the dashboard editor, click **Add card**, search for **Kärcher Vacuum Card**, and pick your vacuum entity. That is the whole setup — the card finds every companion entity (battery, map, current room, cleaning time and area, cleaning mode, water level, error, robot status) on the vacuum's own device.

The visual editor also sets the card height and an opt-in debug footer showing the loaded card version, HA version, state and map size — useful for confirming which card build a browser actually loaded, past the resource cache.

The card finds every companion entity (map, battery, selects, sensors) on the vacuum's own device, so renamed entities are picked up automatically. To point one field at a different entity, open **Advanced — entity overrides** in the editor and set it there; an override always wins.

On a YAML-mode dashboard, where the visual editor is unavailable, the same card is:

```yaml
type: custom:karcher-vacuum-card
vacuum_entity: vacuum.my_robot_vacuum
```

Every editor field has a YAML key: `card_height`, `show_debug`, `card_style`, and one `<name>_entity` key per companion entity (`battery_entity`, `map_entity`, `current_room_entity`, …).

### Card look

The card keeps its Kärcher look (yellow accent) by default. To match your Home Assistant theme instead, turn on **Use the Home Assistant look** in the card editor, or set `card_style: ha`. That look uses the theme's primary colour, Home Assistant's fonts and tonal controls, and puts the Rooms / Zone control in its own row above the map.

### Card capabilities

- Renders the live floor plan; refreshes automatically when the map updates
- Pinch to zoom, drag to pan once zoomed (ctrl/trackpad scroll on desktop), with a reset-zoom button
- Room pills on the map are labelled with the room name; the room list below shows each room's mapped area (m²)
- A **Rooms / Zone** control switches what a drag does (floating on the map; with the Home Assistant look, in its own row above it)
- **Rooms** — tap a room to select it (highlights); tap again to deselect; **Start** cleans the selected rooms, or the whole home if none are selected
- **Zone** — drag a rectangle on the map, then tap **Clean area** to clean just that area
- **Customise tab**, in the sheet below the map — set per-room cleaning order, mode, fan speed, water level, repeat passes, and custom-settings toggle; drag to reorder rooms
- The active tab (Standard / Customise) is persisted on the robot and restored automatically on page reload, matching the behaviour of the official Kärcher app
- State-aware control buttons: Play/Pause · Stop · Dock · Locate
- Fan speed and cleaning mode selectors (fan speed is disabled in Mop-only mode)
- Mop water level selector (disabled in Vacuum-only mode)
- Battery level, status line (including the current room), and three stat tiles: cleaned area, duration, and when the last run finished
- Error banner when the robot reports a fault, showing the specific fault description (e.g. "Bumper fault") rather than a generic message

---

## Localization

**In Home Assistant**, this integration ships **English, Romanian, German, French, Italian, Spanish, and Dutch**. Home Assistant uses your account language automatically — there is nothing to configure. Translations cover the setup and re-authentication flow, entity names and states (including the 50+ robot fault and status messages), repair notifications, and the custom Lovelace card (buttons, status line, map legend, room list, and settings sheet — the card follows your Home Assistant language). All languages are kept complete and in sync, enforced in CI.

**In Apple Home**, the interface is localized by iOS itself: the standard robot-vacuum controls and mode names appear in your device's system language, so Apple Home is translated regardless of this integration (and is not limited to the languages above).

The only text that is never translated is your **room names** — they come from your Kärcher account and appear exactly as you named them in the Kärcher app, in both Home Assistant and Apple Home.

Contributions of additional Home Assistant languages are welcome — see [Contributing](#contributing).

---

## Apple Home via Matter

Requires [Home Assistant Matter Hub](https://github.com/RiDDiX/home-assistant-matter-hub) (HAMH) and **iOS/tvOS 26 or newer**. Tested against HAMH **v2.0.56**; earlier versions may work but have not been tested.

### Bridge setup (one-time)

In the HAMH web UI, create a new bridge:

1. Give it any name (e.g. `Kärcher RCV5`).
2. Enable **Server Mode**.
3. Add your vacuum entity (e.g. `vacuum.karcher_rcv5`) to the entity filter.
4. Click the vacuum row and set **Matter Device Type** to **Robot Vacuum Cleaner**.
5. Map the optional entities:
   - **Cleaning Mode** → `select.<name>_cleaning_mode`
   - **Mop Intensity** → `select.<name>_water_level`
   - **Current Room** → `sensor.<name>_current_room`

### Map rooms to Home areas (one-time, enables room picker)

For the Apple Home room picker to work, each vacuum room must be mapped to a Home Assistant area:

1. In Home Assistant, go to **Settings → Devices & Services → Entities** and open `vacuum.<name>`.
2. In the entity detail, find **Vacuum area mapping** and click **Configure**.
3. Assign each room reported by the robot to a matching Home Assistant area (create areas first if needed).

HAMH reads this mapping at startup and exposes the rooms as selectable areas in Apple Home. Without it the room picker is not shown.

### Pair with Apple Home (one-time)

HAMH shows a Matter QR code. In the **Home** app, tap **Add Accessory → More Options** and scan it.

### What appears in Apple Home

- Start / Stop / Return to Base
- Locate — plays a sound on the robot to find it (Home app *Identify*)
- Battery percentage
- Room picker — select one or more rooms before pressing Start
- Fan speed: Quiet / Automatic / Max
- Cleaning type: Vacuum / Mop / Vacuum and Mop
- Mop intensity: Quiet / Automatic / Max (visible when a mop mode is active)
- Per-room progress rings: each selected room shows a spinner while being cleaned, then a filled ring when complete

---

## Live Activities (Lock Screen)

A clean can be shown live on your phone's Lock Screen — iPhone Live Activity and Dynamic Island, or the Android notification shade and status-bar chip — updating as the robot moves from room to room and clearing itself once the robot has finished.

Requires the Home Assistant companion app on **iOS 17.2+** or **Android 16+**, with Live Activities enabled for Home Assistant in the phone's settings.

### Setup

The integration ships a blueprint, so there is no YAML to edit.

1. [![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fvosadci%2Fkarcher-rcv5-ha%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fkarcher_home_robots%2Fkarcher_home_robots_live_activity.yaml)

   Or, in Home Assistant: **Settings → Automations & scenes → Blueprints → Import Blueprint**, and paste:
   `https://github.com/vosadci/karcher-rcv5-ha/blob/main/blueprints/automation/karcher_home_robots/karcher_home_robots_live_activity.yaml`

2. **Settings → Automations & scenes → Create automation → Use blueprint**, and pick **Kärcher robot vacuum Live Activity**.
3. Choose your robot's vacuum entity and the phone to notify. Save.

Three settings are optional, under **Options**: how long a new room must persist before the card updates (30 seconds by default, which stops a brief cross into a neighbouring room from redrawing the card); how long the robot must stay parked before the card clears (15 seconds by default, giving a Suction Station time to begin emptying — set it to 0 if you have a plain charging dock); and which dashboard opens when the card is tapped.

### What it shows

The robot's name, and its state with the current room — `Cleaning · Kitchen`. The state follows the vacuum entity, so a pause, a return to dock, or a fault appear as they happen. The card switches to `Emptying` while the Suction Station runs, `Locating` while the robot re-locates itself, and `Offline` if the robot drops off the cloud. It clears automatically once the robot is parked and the Suction Station empty — if one runs — has finished. A fault keeps the card on screen rather than clearing it.

> **One sound per clean.** iOS plays a notification sound when an activity first appears; every later update is silenced by the blueprint. Running two robots is fine — each gets its own card.

---

## How Data Updates

- **Push first.** The robot pushes every state change over MQTT, so status, battery and room changes show up almost at once.
- **Poll as a fallback.** Every 30 seconds the integration also asks the robot for its state through the cloud. This catches anything a dropped push missed.
- **Map.** While the robot is cleaning or returning, the map refreshes about every 10 seconds (5 seconds on models that need a fresh upload each time). When it is idle, the map only changes after the robot builds a new one.
- **Outages.** One failed poll is ignored. After two in a row, the entities become unavailable and the log says so once. After an hour, a repair issue appears. Both clear on their own once the cloud answers again.

---

## Use Cases

- **Clean while nobody is home**: start a clean when the last person leaves, and send the robot back to the dock when someone arrives.
- **Room by room from Apple Home or a dashboard**: map the robot's rooms to Home Assistant areas, then clean the kitchen after dinner with one tap or a voice command.
- **Stay on top of maintenance**: get a notification when the dust box is full or a brush needs replacing, instead of finding out from the app.
- **Know when it's stuck**: a phone notification with the exact fault ("Wheel lifted", "Dust box full") the moment the robot stops.

---

## Automation Examples

Replace `my_robot` with your robot's name as it appears in its entity IDs.

**Clean when the house is empty.**

```yaml
automation:
  - alias: Vacuum when nobody is home
    triggers:
      - trigger: numeric_state
        entity_id: zone.home
        below: 1
        for: "00:10:00"
    conditions:
      - condition: state
        entity_id: vacuum.my_robot_vacuum
        state: docked
    actions:
      - action: vacuum.start
        target:
          entity_id: vacuum.my_robot_vacuum
```

**Clean the kitchen after dinner.** First map the robot's rooms to areas, as described in [Map rooms to Home areas](#map-rooms-to-home-areas-one-time-enables-room-picker).

```yaml
automation:
  - alias: Kitchen after dinner
    triggers:
      - trigger: time
        at: "20:30:00"
    actions:
      - action: vacuum.clean_area
        target:
          entity_id: vacuum.my_robot_vacuum
        data:
          cleaning_area_id:
            - kitchen
```

**Notify on a fault.**

```yaml
automation:
  - alias: Robot needs help
    triggers:
      - trigger: state
        entity_id: binary_sensor.my_robot_error
        to: "on"
    actions:
      - action: notify.notify
        data:
          message: "Robot stopped: {{ state_translated('sensor.my_robot_robot_status') }}"
```

---

## Known Limitations

- **Cloud-only.** These robots have no local API; all control goes through the 3iRobotix cloud. An internet outage or vendor-side maintenance will make the robot unreachable from Home Assistant.
- **One robot per config entry.** Multi-robot accounts are supported but require adding the integration once per robot.
- **Map requires a completed clean.** The robot only uploads its floor plan after finishing a full cleaning cycle. Run one complete clean before expecting the map image or room list to appear.
- **2.4 GHz Wi-Fi only.** The firmware does not connect to 5 GHz.
- **No schedule management.** Cleaning schedules can only be set in the Kärcher app; they are not exposed as Home Assistant entities.
- **No custom-path cleaning, and no-go zones are read-only.** Whole-home, per-room and drawn-area cleaning all work; a no-go zone is drawn on the map but can only be edited in the Kärcher app.

---

## Known Issues

**Apple Home: room progress rings mark a transit room as cleaned.**
A room the robot merely passes through can show as "cleaned" in Apple Home, because HAMH's progress rings are driven by robot position (the `current_room` sensor), not by actual floor coverage.

---

## Troubleshooting

**Login fails with the correct password.**
Check the region setting. Accounts are region-bound — an EU account will not authenticate against the US endpoint. To change it, use [Reconfigure](#reconfigure). If the region is correct, try logging in through the Kärcher Home Robots app to verify the credentials.

**`Reauthentication required` banner appears.**
The saved password is no longer valid. Go to **Settings → Devices & Services → Kärcher Home Robots → Reauthenticate** and enter the current password. The integration handles normal token expiry automatically; you only see this prompt when the credentials themselves have changed.

**Setup fails because a device could not be parsed.**
One of the robots on your Kärcher account returned a device record the integration's cloud library could not read, which blocks setup for *every* robot on that account — the whole device list has to parse before any robot is set up. Please open an issue and attach your diagnostics.

**Entities go unavailable.**
The 3iRobotix cloud is unreachable. The integration recovers automatically when the connection is restored — no user action is needed. After one hour of continuous unavailability, a **repair** issue appears in Home Assistant with details; it dismisses itself on the next successful poll.

**Room list is empty.**
Run a complete cleaning cycle so the robot builds and uploads its map. The room list populates on the next successful update after the cycle finishes.

**Fan speed shows as unavailable.**
This is expected when Mop-only cleaning mode is selected — the robot has no suction in that mode.

**Map image does not update.**
The map image refreshes on dock and every 10 s during active cleaning. If it never appears, check that the robot has completed at least one full clean (see above) and that `image.<name>_map` is enabled in the entity registry.

**Card shows the wrong entity, or a field stays empty.**
The card looks up every companion entity on the vacuum's own device (see [Lovelace Card](#lovelace-card)). A field stays empty if that entity is disabled in the entity registry; enable it, or set the matching `_entity` override key in the card config to point at the entity you want.

For anything not covered here, download diagnostics (**Settings → Devices & Services → Kärcher Home Robots → ⋮ → Download diagnostics**) and attach them when opening an issue.

---

## Security

- **REST is certificate-pinned.** Every cloud API call is checked against a hardcoded SHA-256 fingerprint of the 3iRobotix server certificate; no CA and no system trust store is consulted, and there is no fallback.
- **MQTT is encrypted but not authenticated.** The `karcher-home` library connects to the broker with certificate verification disabled (`karcher/mqtt.py`, `# TODO validate certificate`). Traffic is encrypted; the server's identity is not checked. This integration's own code never disables verification, but it drives that client, so the limitation is real. See [doc/LIBRARY.md](doc/LIBRARY.md).
- Credentials, tokens, serial numbers, and MQTT payloads are never logged above the `DEBUG` level.
- No telemetry is sent anywhere other than the vendor cloud the robot itself communicates with.

To report a vulnerability privately, see [SECURITY.md](.github/SECURITY.md).

---

## Contributing

Adding a robot model takes one row in one file — or just an issue with the
product ID, if you would rather not open a PR. See
[CONTRIBUTING.md](CONTRIBUTING.md).

- [CONTRIBUTING.md](CONTRIBUTING.md) — adding a model, support tiers, dev setup, PR expectations
- [ARCHITECTURE.md](ARCHITECTURE.md) — module map, layer rules, error taxonomy
- [doc/LIBRARY.md](doc/LIBRARY.md) — the pinned cloud-protocol library: risk, fork triggers, TLS posture
- [CLAUDE.md](CLAUDE.md) — development commands and constraints

---

## Acknowledgements

- [`karcher-home`](https://github.com/lafriks/karcher-home) by [@lafriks](https://github.com/lafriks) — underlying cloud-protocol library
- [Home Assistant Matter Hub](https://github.com/RiDDiX/home-assistant-matter-hub) by [@RiDDiX](https://github.com/RiDDiX) — Apple Home bridge

---

## Licence

MIT — see [LICENSE](LICENSE).

*Not affiliated with Kärcher SE & Co. KG or 3iRobotix Co., Ltd. All trademarks are the property of their respective owners.*
