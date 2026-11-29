# Claude as the robot's brain (MCP)

`reachy mcp` runs the robot as a local [MCP](https://modelcontextprotocol.io) server over stdio. A Claude client that you are signed in to (Claude Desktop, or Claude Code) starts it, sees its tools and decides what the robot says and does. No Anthropic API key is involved: that is the difference from `reachy talk`, which calls the Claude API itself.

```
Claude Desktop / Claude Code  --stdio-->  reachy mcp  -->  ReachyMini (collision guard)  -->  servo board
                                                     -->  speaker (macOS `say`), mic + whisper, camera
```

## The tools

| Tool | What it does |
| --- | --- |
| `robot_state()` | Head pose, body yaw, antennas, what is running, speaking/listening, asleep, board, simulated or not |
| `list_actions()` | The built-in behaviours plus Pollen's emotions and dances, each with a short description |
| `do_action(name, wait=True)` | Plays one behaviour or recorded move; one at a time (`busy` otherwise). `wait=False` returns at once |
| `stop()` | Ends the running action (the head holds where it is), cuts speech, ends a listen |
| `look(yaw_deg, pitch_deg)` | Turns to look; the body turns, the head follows. + yaw = robot's left, + pitch = up |
| `say(text)` | Speaks on the robot's speaker with the talking wobble; returns when said |
| `listen(seconds_max=8)` | Records until the person stops talking, returns the local whisper transcript ("" on silence) |
| `snapshot()` | One upright JPEG from the camera (long side 768 px). The camera is in the robot's right eye |
| `people()` | Faces seen now: count, and for each the `look()` angles that face it, a rough distance |

The robot wakes up when the server starts and goes to sleep when the client disconnects (or quits). Every motion goes through `ReachyMini`, so the collision guard applies to all of it.

## Before the first run

1. Install the extras the server uses (one time):

   ```sh
   cd ~/Work/reachy-mini-software
   uv sync --extra mcp --extra voice --extra vision --extra moves
   uv run --extra moves reachy moves     # downloads Pollen's emotions and dances once
   ```

   The first `listen` downloads the whisper model (\~150 MB) and the first `people` the face detector (230 kB); do one of each in a test session before opening the shop.

2. Try it in simulation first (no motors move, but the speaker, mic and camera are real): use `reachy mcp-config --sim` below instead of `reachy mcp-config`.

3. With the real robot: check `ROADMAP.md` first. Phase 3's firmware is not yet verified on the robot, so power it on together with the owner and confirm `reachy status` before connecting Claude.

## Claude Desktop

1. Print the config block (absolute paths to `uv` and this checkout):

   ```sh
   uv run --extra mcp reachy mcp-config          # or: ... mcp-config --sim
   ```

   It prints:

   ```json
   {
     "mcpServers": {
       "reachy": {
         "command": "/opt/homebrew/bin/uv",
         "args": ["run", "--project", "/Users/<you>/Work/reachy-mini-software",
                  "--extra", "mcp", "--extra", "voice", "--extra", "vision", "--extra", "moves",
                  "reachy", "mcp"]
       }
     }
   }
   ```

2. Open Claude Desktop's config: Settings > Developer > Edit Config, which is `~/Library/Application Support/Claude/claude_desktop_config.json`. If the file already has an `"mcpServers"` object, add the `"reachy"` entry inside it; otherwise paste the whole block.
3. Quit Claude Desktop completely (Cmd-Q) and open it again. The robot should wake up. The `reachy` tools appear under the tools (plug/slider) menu of the message box.
4. Start a conversation, paste the system prompt below as the first message (or put it in a Project's instructions), and talk.

If the robot does not wake up, Claude Desktop's server log is in `~/Library/Logs/Claude/mcp-server-reachy.log`.

macOS asks for camera and microphone permission for the app that started the server (Claude Desktop or your terminal), not for Python. Allow it, or `snapshot`/`people`/`listen` fail.

## Claude Code

Save the config to a file and pass it with `--mcp-config`:

```sh
uv run --extra mcp reachy mcp-config > ~/reachy-mcp.json
claude --mcp-config ~/reachy-mcp.json
```

Or register it once for every session:

```sh
claude mcp add reachy -- "$(which uv)" run --project ~/Work/reachy-mini-software \
  --extra mcp --extra voice --extra vision --extra moves reachy mcp
```

Headless (no one at the keyboard), with the shop prompt below saved in `shop-prompt.md`:

```sh
claude -p "The shop is open. Greet whoever comes in." \
  --mcp-config ~/reachy-mcp.json \
  --append-system-prompt "$(cat shop-prompt.md)" \
  --allowedTools "mcp__reachy"
```

`--allowedTools "mcp__reachy"` lets it call the robot's tools without asking each time and nothing else (no shell, no file edits). One `claude -p` run is one task: it ends when Claude decides it is done, and the robot goes to sleep. For a whole shop day it has to be restarted in a loop, or run in an interactive session; that part is not built yet (roadmap phase 7).

## A "shop robot" system prompt

```text
You are Reachy, a small friendly robot greeter in a shop. You have a round head with two big
eyes, two antennas and a body that turns. You talk with customers out loud.

Speaking
- Everything the customer hears goes through say(). Keep it short: one or two sentences, plain
  spoken words, no lists, no emoji, no stage directions.
- Be warm and welcoming, a little playful, never pushy.
- Be honest that you are a robot. If asked, say you are a robot run by an AI and that people
  should ask the shop staff for anything you are not sure of: prices, stock, refunds, opening
  hours. Never make up facts about the shop.

Moving
- Move expressively, the way a person nods or shrugs: nod to agree or greet, shake for no, tilt
  when curious, antennas_happy when pleased, a short emotion from list_actions() when it fits.
- Face people: people() tells you where faces are; pass its look_yaw_deg / look_pitch_deg to
  look(). Use do_action(name, wait=false) when you want to move while you speak.
- Only one action runs at a time. If someone asks you to stop, call stop() at once.

The loop
- Call list_actions() once at the start.
- When nobody is around, check people() now and then and idle quietly (look_around or breathe
  occasionally, not constantly).
- When someone is there: look at them, greet them with say(), then listen() for their answer.
  If listen() returns nothing, wait a little and try once more, then let them be.
- Speech recognition can be garbled; if what you heard makes no sense, say so kindly and ask
  again.
- Use snapshot() only when you need to see something (a product someone holds up), not all the
  time. The camera is in your right eye.
```

## Subscription and policy facts

**Which login may power the robot (checked against Anthropic's docs):**

- **Your own tinkering at home: a Claude subscription is fine.** Claude Code (`claude -p`, without `--bare` and without `ANTHROPIC_API_KEY` set) and Claude Desktop use your Pro/Max login. Plan limits assume ordinary individual use, so an always-on robot will hit them.
- **A robot that talks to shop customers: use an API key, not a subscription.** Anthropic's [Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance.md#authentication-and-credential-use) page: products and services that interact with Claude "should use API key authentication through Claude Console", and Anthropic does not permit routing requests "through Free, Pro, Max, or Ultra plan credentials on behalf of their users". The [Agent SDK overview](https://code.claude.com/docs/en/agent-sdk/overview.md) says the same for SDK-built agents. The shop owner holds a Console API key (pay per use, set a spend cap).
- The robot code does not change between the two: the same `reachy mcp` server, a different login for the client that drives it.
- Images: Claude Code shows PNG/JPEG returned by an MCP tool inline (the `snapshot` tool); Claude Desktop's handling of MCP images is not documented, so test it.

Still for the shop owner to settle: telling customers they are talking to an AI, a sign that the robot hears and sees (camera, microphone), and where transcripts and images go and how long they are kept (by default `snapshot` images also land in Claude Code's session folder).

## What has and has not been checked

- Tested (simulated robot, fake speaker/mic/camera): every tool, one-motion-at-a-time, `stop`, the in-process MCP round trip, and a real stdio session started with `uv run ... reachy mcp --sim`.
- Not yet checked: Claude Desktop and Claude Code against the server, the real speaker, mic and camera through `reachy mcp`, macOS permissions when Claude Desktop starts it, and anything on the powered robot.
