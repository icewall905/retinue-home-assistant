# Retinue for Home Assistant

Retinue adds a conversation agent that answers with a self-hosted Retinue server.
Home Assistant sends the text of a turn to Retinue, streams the reply back and
speaks it, so one Assist pipeline can use the tools, routing and memory Retinue
already has.

Requires **Home Assistant 2026.8.2 or newer** (the `homeassistant` field in
`hacs.json`) and a Retinue server whose `GET /v1/info` reports `"version": 1` and
`"streaming": true`. Home Assistant has to reach the Retinue base URL over the
network — a LAN address, a VPN or a TLS reverse proxy.

## Install

The integration is published at
<https://github.com/icewall905/retinue-home-assistant> and is not in the HACS
default list.

Both install paths need the Retinue base URL and conversation API key. In the
Retinue admin console open the **Settings** tab and find **Connect Home
Assistant**: copy the **Retinue URL**, press **Reveal** and copy the **API key**.
That key is the conversation API key — `POST /v1/converse` and the optional
bridge accept it as `Authorization: Bearer <key>`.

### HACS (recommended)

1. HACS → Integrations → ⋮ → **Custom repositories**.
2. Add `https://github.com/icewall905/retinue-home-assistant` with category
   *Integration*.
3. Search HACS for **Retinue**, install it, and restart Home Assistant.
4. Open **Settings → Devices & services → Add integration → Retinue**, then
   enter the URL and key.

HACS picks up a new version from the repository, so the manual download is only
needed when HACS is unavailable.

### Manual

1. In the same console panel press **Download Retinue**. The browser saves
   `retinue-home-assistant-<version>.zip`, named after the `version` field of
   `custom_components/retinue/manifest.json`.
2. Extract the archive into your Home Assistant **configuration directory** — the
   folder that holds `configuration.yaml`. The archive contains
   `custom_components/retinue/` and a copy of this file, so after extracting,
   `custom_components/retinue/manifest.json` must sit in the same directory as
   `configuration.yaml`. Replace an older copy rather than merging into it.
3. Restart Home Assistant.
4. Open **Settings → Devices & services → Add integration → Retinue** and enter
   the base URL and API key.

A rejected key is reported as *Retinue rejected this API key*, an unreachable
server or a server without streaming support as *Could not connect to a Retinue
server that supports streaming*, and a malformed URL as *Enter a valid HTTP or
HTTPS base URL*.

Home Assistant then creates a conversation entity named after the Retinue
assistant and shows Retinue in the conversation-agent picker. Use a separate
test Assist pipeline (Settings → Voice assistants) before switching a satellite
to it.

## Options

Settings → Devices & services → Retinue → **Configure**. Saved options reload
the entry immediately, so the conversation entity and the bridge pick them up
without a restart.

- **Assistant** — which Retinue assistant the conversation entity answers as.
  The list comes from `GET /v1/info`; when Retinue is unreachable the dialog
  still opens and keeps the current value.
- **Prefer Home Assistant intents** (default on) — sentence triggers and matched
  local intents are handled inside Home Assistant before Retinue is contacted,
  so routine commands keep working while Retinue is down. Text no local intent
  matches is sent to Retinue. Turn it off to send every turn to Retinue.
- **Share these Assist-exposed entity states** (default empty) — the optional
  state bridge, described below. At most 256 entities.

## Entities

Each configuration entry provides three entities:

- `conversation.<assistant>` — the conversation agent. `_async_handle_message`
  sends `text`, `turn_id`, `conversation_id`, `language`, `agent_id`,
  `assistant_id`, `device_id`, `satellite_id`, `area_id`, `user_id` and the last
  four user/assistant exchanges as `history` to `POST /v1/converse` with
  `Accept: text/event-stream`. Entries that share states also send their
  bridge ID. Progress deltas go through the normal Assist speech stream, so
  playback can begin early with a streaming-capable TTS engine and satellite.
- `binary_sensor.<assistant>_backend` — backend availability, independent of
  local intents. It is on while `GET /healthz` answers `{"status": "ok"}` and is
  polled every 30 seconds. It stays available when Retinue is down and reports
  off, so an automation can tell "backend unreachable" from "entity missing".
- `sensor.<assistant>_last_turn_latency` — duration of the last turn in
  milliseconds, updated after every conversation turn and every `retinue.ask`
  call. It is `unknown` until the first turn and stays available while Retinue is
  down.

## Services

- **`retinue.ask`** — `text` (required, 1–8192 characters), and optionally
  `entry_id`, `language` and `conversation_id`. It posts a single JSON turn to
  `POST /v1/converse` (no streaming) and returns the reply as the response
  variable, with `text`, `turn_id`, `conversation_id` and `silent`. `entry_id` is
  only needed when more than one Retinue entry is configured.
- **`retinue.reload`** — administrator only. Reloads a configuration entry,
  reconnecting the conversation agent and the bridge. `entry_id` is optional
  when a single entry exists.

```yaml
action: retinue.ask
data:
  text: What is on the calendar tomorrow?
response_variable: reply
```

## State bridge (optional)

Select entities under **Share these Assist-exposed entity states** to keep a
read-only snapshot of their state on the Retinue side. The integration opens an
authenticated WebSocket to `wss://<base URL>/v1/bridge` and sends
`{"type": "snapshot", "bridge_id": "<config entry ID>", "states": {...}}` whenever
a selected entity changes, and about every 15 seconds otherwise, waiting for
`{"type": "ack"}` after each one. `bridge_id` is the configuration entry ID, so
it stays the same across restarts and reloads.

- Only entities that are exposed to Assist are sent; an entity you unexpose stops
  being shared at the next snapshot.
- Each entry carries the current `state` and its `area_id`.
- The bridge is a snapshot only: Retinue cannot call services or send commands
  through it.
- Leave the selection empty (the default) to disable the bridge entirely.
- Reconnects are retried with exponential backoff from 1 to 30 seconds.

## Troubleshooting

| Symptom | Cause |
| --- | --- |
| *Retinue rejected this API key* | The key differs from `RETINUE_API_KEY` on the server, or the URL points at another service. |
| *Could not connect to a Retinue server that supports streaming* | The URL is unreachable from Home Assistant, the server has no database or `/v1/info` reports no streaming support. |
| *Enter a valid HTTP or HTTPS base URL* | The URL is not `http://` or `https://`, or it carries a query string, a fragment or user credentials. |
| Turn ends with an error | The reply timed out after 25 seconds, or the stream ended before its `done` event. Retinue turns that end in an `error` event are reported as *The Retinue model could not finish the reply*. |

A redirect from `http` to `https` is not followed; enter the address the server
actually serves.

## Repository layout

This repository is the public home of the integration. Its source of truth is
the `ha-integration/` directory of the Retinue monorepo; changes are copied here
so HACS has `custom_components/` at the repository root. Keep the two in step:
the Retinue console serves the same files as a zip.

## Development checks

From `ha-integration/`:

```bash
python3 -m compileall -q custom_components/retinue
python3 - <<'PY'
import json, pathlib
root = pathlib.Path("custom_components/retinue")
for path in root.rglob("*.json"):
    json.loads(path.read_text(encoding="utf-8"))
assert json.loads((root / "strings.json").read_text()) == \
    json.loads((root / "translations/en.json").read_text())
PY
```

`.github/workflows/validate.yml` runs `hassfest` and the HACS action, and applies
to the split repository, where `custom_components/` is at the root.

### Assist Speaker ID

When the Assist pipeline uses **Speech to text with speaker**, Retinue reads
Assist Speaker ID's result for that utterance and forwards a recognized display
name to the agent. The Retinue turn log shows the recognition status and, for
a recognized speaker, their name and mapped Home Assistant person. Typed
requests and plain speech-to-text work without this optional integration.
Probable matches never become a person's identity.

For private facts and personal reminders, link the enrolled voice to a Home
Assistant person with a user account, and map that authenticated account to
the existing Retinue person scope. The Assist request's authenticated account
must agree with the recognition result. Reminders also require Retinue's
existing scheduling permissions. Retinue does not replace the Assist account
with an account inferred from the voice.

Enroll and manage those voices in the Retinue console under **People › Voice
ID**. It starts and stops a recording through the `speaker_id` services, so the
satellite still speaks the guide that walks the person through it, and it lists
each voice with its sample count and the Retinue person it maps to, so you can
check the mapping there instead of on the Home Assistant device.

### Animal sounds

Ask a Retinue Assist satellite “What sounds does a dog make?”, “What does a
giraffe sound like?” or “Play a dragon sound.” Retinue picks a bundled recording
and the integration plays it on the satellite that heard the request. This
works for household voices without a speaker profile and requires an Assist
satellite that supports the Home Assistant Announce action. The recordings
and their credits ship with Retinue under `/assets/animal-sounds/`.
