# OnlineCOC

[简体中文](README.zh-CN.md) · [Engine design](docs/current/design/project-overview.md) · [Development process](PROCESS.md) · [Update notes](UPDATE-NOTES.md)

OnlineCOC is a prototype engine for running multiplayer tabletop RPGs. The host's computer resolves actions and saves the room between sessions. Players use a browser and see the information their characters are allowed to know.

<details>
<summary>Design philosophy and architecture</summary>

OnlineCOC aims to bring the improvisation of an in-person tabletop game online. The computer handles calculations, tracks discoveries and saves the session, giving the game master (GM) more time to respond to players. When someone tries something the rules did not anticipate, the GM can use AI to draft a rule or add content during play and decide how to resolve the action.

The game interface and host backend are separate. Development currently focuses on the backend. The engine provides Lua rule authoring, execution and development tools, with modules for networking, AI and localization. Rulepack authors supply the mechanics, story, audiovisual assets and interactions for their own games. They can test their rules in a room as they build. Visual authoring tools for beginners are a possible future addition. [Engine architecture](docs/current/engineering/first-test.md) · [Rulepack development guide](rulepacks/README.md) · [Lua authoring guide](docs/current/engineering/lua-authoring.md)

</details>

**Team roles**　Zion leads engineering development and iteration. yakiex defines requirements, follows up on feedback and tests changes.

<a id="play-stumpsville"></a>

## Try a rulepack · Stumpsville

<details>
<summary>Expand for the Windows download, first-session walkthrough and videos</summary>

This example uses the **Stumpsville** rulepack. The host needs Windows 10/11 x64. One computer with two browser tabs is enough to try the GM and player roles. The preview includes the runtime for offline installation. [Release notes](https://github.com/sd5913/OnlineCOC/releases/tag/v0.1.0-preview.5)

**Launch the example**

1. Download the [Win64 preview ZIP](https://github.com/sd5913/OnlineCOC/releases/download/v0.1.0-preview.5/OnlineCOC-Win64-v0.1.0-preview.5.zip).
2. Extract the entire ZIP to a short, writable path such as `D:\Games`.
3. Double-click `OnlineCOC-preview\Start.cmd`. The Stumpsville host panel opens after offline setup.

<a id="from-source"></a>

From a full source checkout, use these two steps instead:

1. Run [setup-game.cmd](engineering/setup-game.cmd) with internet access.
2. When `GAME_RUNTIME_READY` appears, run [start-panel.cmd](rulepacks/stumpsville/start-panel.cmd).

**Host a local session**

1. Create a save slot in the host panel.
2. Set an initial password of at least eight characters.
3. Click **启动房间** to start the room.

**Take both seats on one computer**

1. Sign in to the room as `kp` with the slot password.
2. Click **一键开场** on the GM's Room page.
3. Open the room address in a second browser tab.
4. Sign in as `player1` with the slot password.
5. Submit a preset character from the player tab.
6. Approve the character under **裁决** in the GM tab.
7. Confirm readiness in the player tab.

Keep the host panel and GM tab open during play. For character rules, combat and map controls, see the [Stumpsville player guide](rulepacks/stumpsville/docs/current/player-guide.md). [Save and resume](rulepacks/stumpsville/docs/current/usage.md) · [Credits and licensing](rulepacks/stumpsville/docs/current/sources.md)

<a id="multiplayer"></a>
<a id="room-ai"></a>

**Other ways to play**

Double-click `Tools.cmd` in the preview folder for multiplayer, AI settings or the engine console.

- **Same LAN.** Friends join using the player address shown on the host's LAN panel. [LAN setup](rulepacks/stumpsville/docs/current/usage.md)
- **Remote play.** The host needs publishing authorization and trusted HTTPS. Players join with a URL and room code. [Web hosting guide](rulepacks/stumpsville/docs/current/web.md)

**Room AI**

New Win64 rooms start with the project AI trial (`onlinecoc-trial`) selected. Open the room’s AI assistant and send a message. No trial code, DeepSeek account or key is needed. New rooms share public room data by default. The GM controls access to private and GM-only material.

The shared trial closes **3 February 2027 at 00:00 (UTC+8)** or when the **CNY 30 project budget** can no longer cover the next request, whichever comes first. Players can keep playing after it closes.

- **Existing room:** select `onlinecoc-trial` in the GM’s room AI settings and save.
- **Check availability:** open `Tools.cmd` → **AI settings** to see the server and quota status.
- **Use a personal account:** save your own key in **AI settings**, then select `deepseek-main` in the room. Personal-key calls use your DeepSeek account. [Create a DeepSeek key](https://platform.deepseek.com/api_keys) · [Room AI guide](rulepacks/stumpsville/docs/current/integrations.md)

**Trailer · 33 seconds**

Follow a mouse into Stumpsville, then watch the keeper approve an AI-drafted rule and a player roll against the new target. The demo uses a local model simulator.

https://github.com/user-attachments/assets/8a0552ea-d39d-47b5-bba1-de39b7c20190

**First-session walkthrough · 1 min 13 sec**

Start with `Start.cmd`, open a room, switch between keeper and player, and follow the first clue. Both videos have Mandarin narration and on-screen Chinese and English captions.

https://github.com/user-attachments/assets/74836b64-f2d5-47cb-bb33-ebf2b371c3a8

</details>

<a id="engine-demo"></a>

[Base engine QuickStart](docs/current/engineering/desktop-tools.md) · [Documentation](docs/README.md) · [Feedback](feedback/README.md)
