# Networking & Persistence in Enforce Script

## Architecture Overview

DayZ uses a client-server model. Server is authoritative. Key mechanisms:

1. **SyncVars** — Automatic variable synchronization (server → clients)
2. **ScriptRPC** — Manual remote procedure calls (bidirectional)
3. **Persistence** — OnStoreSave/OnStoreLoad for server restart survival

4. **Inventory commands (1.30)** — not SyncVars. Retail `DayZPlayerInventory` no longer runs `ProcessInputData` (method still at `dayzplayerinventory.c:3358`; call sites are `#ifdef DIAG_DEVELOPER` + `IsOldProcessInputDataEnable()`, `:668-687` and `:734-744`). Live split: `ValidateInventoryCommandServer` (`:3452`), `ExecuteInventoryCommandServer` (`:3552`), `ExecuteInventoryCommandClient` (`:3620`), `ExecuteInventoryCommandRemote` (`:3684`). Desync repair: `INPUT_UDT_INVENTORY_CHECK = 16` (`_constants.c:19`), `OnInventoryCheck` (`dayzplayerinventory.c:5083`), cap 5 items / 500 m (`dayzplayerinventory.c:163-164`). Hand FSM: 1.30 guards auto-pass only `e.m_IsRemote` (1.29 was `m_IsJuncture || m_IsRemote`); `HandGuardIsNotSurrendered` (`Hand_Guards.c:405`). Bodies: `references/dayz-1-30-enforce-script.md`.

---

## SyncVars (RegisterNetSyncVariable)

SyncVars automatically replicate member field changes from server to all clients.

### Registration — MUST be in Constructor

```
class LF_MyDevice extends ItemBase
{
    // Declare the synced field
    bool m_PoweredNet;
    int m_LoadPercent;
    float m_Temperature;

    void LF_MyDevice()
    {
        // Register in constructor — NOT in EEInit, NOT anywhere else
        string varPowered = "m_PoweredNet";
        RegisterNetSyncVariableBool(varPowered);

        string varLoad = "m_LoadPercent";
        RegisterNetSyncVariableInt(varLoad, 0, 100);  // min, max for compression

        string varTemp = "m_Temperature";
        RegisterNetSyncVariableFloat(varTemp, 0.0, 200.0, 2);  // min, max, digits after the decimal point
    }
}
```

**Registration variants:**
- `RegisterNetSyncVariableBool(string varName)` — 1 bit
- `RegisterNetSyncVariableInt(string varName, int min, int max)` — compressed int
- [EXACT][CLAIM-NETSYNC-FLOAT-DIGITS] `RegisterNetSyncVariableFloat(string varName, float min = 0, float max = 0, int precision = 1)` — compressed float. `precision` is the number of digits kept after the decimal point, not a bit count; `min == max` turns quantization off (`scripts/3_Game/Entities/EntityAI.c:2853-2861`, DayZ 1.30.164289; the last parameter is digits after the decimal point at `3_game/entities/entityai.c:2859,2861` in 164200). Vanilla passes `2` for the effect-area radius and heights (`scripts/4_World/Classes/ContaminatedArea/EffectArea.c:99-101`) and `5` for an animation phase in 0..1 (`scripts/4_World/Entities/Building/Underground/Entrance/Land_Underground_Entrance.c:76`).

`Moon:` is the @Moon map mod (33 PBOs, read offline 2026-12-08), cited by PBO path and line.

**When the class is vanilla, the registration hook is `InitItemVariables`.** A `modded class` of an existing item
class has no constructor of its own, so `override void InitItemVariables()`, calling `super` and then
`RegisterNetSyncVariableInt("m_MyCounter", 0, 99)`, is the working place for a per-instance SyncVar on `Clothing` or
`ItemBase`; it runs before `EEInit` (Moon: moongear/scripts/4_World/moongear_suitbreach.c:14-18). Everything else
stays as above: clamp on write, `SetSynchDirty()` only when `GetGame().IsServer()`, and after `OnStoreLoad` write a
default when the read fails and call `SetSynchDirty()` so a restored item shows the right state (same file, :25-30
and :57-64). Reading such a counter on the client is safe — it is synced, and `GetHealthLevel()` is engine-synced —
so a query that mixes both needs no server round-trip.

### Writing SyncVars — Server Only

```
void SetPowered(bool state)
{
    #ifdef SERVER
    m_PoweredNet = state;
    SetSynchDirty();  // Marks entity for sync on next network tick
    #endif
}
```

**Always**: `#ifdef SERVER` guard + `SetSynchDirty()`. Without `SetSynchDirty`,
clients never see the change.

### Reading SyncVars — Client Callback

```
override void OnVariablesSynchronized()
{
    super.OnVariablesSynchronized();

    // m_PoweredNet is now updated on client
    // React to state change (visual updates, sounds, etc.)
    if (m_PoweredNet)
    {
        // Turn on lights, play sound, swap rvmat
    }
    else
    {
        // Turn off lights, stop sound
    }
}
```

**Important**: `OnVariablesSynchronized` fires on the CLIENT when ANY registered
SyncVar changes. You cannot know which specific variable changed — check all
relevant fields.

---

## ScriptRPC — Manual Remote Calls

For complex data or client→server communication, use ScriptRPC.

### Sending (Client → Server or Server → Client)

```
// Client sends to server (target = the entity)
void SendMyRequest(int data1, string data2)
{
    ScriptRPC rpc = new ScriptRPC();
    rpc.Write(data1);
    rpc.Write(data2);

    Object target = m_Device;  // entity the RPC targets
    int rpcId = LFPG_RPC_MY_REQUEST;
    bool guaranteed = true;
    PlayerIdentity identity = null;  // null = server

    rpc.Send(target, rpcId, guaranteed, identity);
    // ScriptRPC is consumed on Send — no need to delete
}

// Server sends to specific client
void SendResponseToClient(PlayerBase player, PlayerIdentity who, int result)
{
    ScriptRPC rpc = new ScriptRPC();
    rpc.Write(result);

    Object target = player;  // ← target = player entity (NOT null, NOT m_Device)
    int rpcId = LFPG_RPC_MY_RESPONSE;
    bool guaranteed = true;

    rpc.Send(target, rpcId, guaranteed, who);
}
```

### ⚠ Server → Client response: `target` MUST be the receiving player entity

This is the single most common reason "the UI never opens, no error in logs."

When your dispatcher routes incoming RPCs through `modded class PlayerBase.OnRPC`
(the LFPG pattern), a server response only reaches that OnRPC handler if the
RPC's `target` is the player entity. Other targets silently drop the RPC on
the client side — no crash, no warning, just nothing happens.

| target arg | identity arg | Where it lands on the client |
|------------|--------------|------------------------------|
| `player` (PlayerBase) | `sender` (identity) | ✅ `player.OnRPC` fires — **use this for every server→client response** |
| `m_Device` (any entity) | `sender` | ⚠ `m_Device.OnRPC` fires — only use if the receiver is on the device, not PlayerBase |
| `null` | `sender` | ❌ Dispatched but rarely reaches PlayerBase.OnRPC — UI won't open. Works for simple "write chat line" RPCs in some builds, flaky for the rest. |
| `null` | `null` | Broadcast to all, no specific handler — avoid |

Real-world incident (LFPG BTC ATM, 2026-04):
- Server response used `rpc.Send(null, CHANNEL, true, sender)` — UI never opened.
- Working sibling handlers (CCTV `HandleLFPG_RequestCameraList`, Sorter
  `HandleSorterConfigRequest`) all use `rpc.Send(player, CHANNEL, true, sender)`.
- Fix: pass the `PlayerBase player` parameter (that the dispatcher already
  hands your server handler) as the `target` in the response `rpc.Send`.

Canonical server→client response pattern, for handlers that receive
`(PlayerBase player, PlayerIdentity sender, ...)`:

```
rpc.Send(player, LFPG_RPC_CHANNEL, true, sender);
```

- `player` (target) — routes the RPC to that player's `PlayerBase.OnRPC` on the client.
- `sender` (identity) — network-layer filter: only that one client receives the packet.

Using only `identity=sender` without `target=player` does restrict the
network delivery, but without a target the client-side handler chain
usually doesn't fire.

### Receiving — OnRPC Override

```
override void OnRPC(PlayerIdentity sender, int rpc_type, ParamsReadContext ctx)
{
    super.OnRPC(sender, rpc_type, ctx);

    if (rpc_type == LFPG_RPC_MY_REQUEST)
    {
        // Server receives from client
        #ifdef SERVER
        int data1;
        if (!ctx.Read(data1))
            return;  // ALWAYS check Read return

        string data2;
        if (!ctx.Read(data2))
            return;

        // Validate sender identity
        if (!sender)
            return;

        // Process request...
        HandleMyRequest(sender, data1, data2);
        #endif
        return;
    }

    if (rpc_type == LFPG_RPC_MY_RESPONSE)
    {
        // Client receives from server
        int result;
        if (!ctx.Read(result))
            return;

        // Update UI...
        return;
    }
}
```

### `ScriptRPC` lists and request/response

[source_verified] `ScriptRPC` writes accept any serializable type, so a list of unknown length travels as its count
followed by the elements — `rpc.Write(list.Count())`, then one `Write` per element — and the receiver reads the count
and loops; no `ParamN` can hold an open-ended list (Moon: moonevents/scripts/4_World/MoonCrashLocator.c:26-40). Two ids make a pull pattern: the client asks once when its own
player is controlled and multiplayer is on (`rpc.Send(this, ID_REQ, true, null)` from `OnPlayerLoaded`), and the server
answers through the same `OnRPC` on the receiving player with `SendTo(this)` (same file, :248-267). A change to the
list schedules `CallLater(MoonCrashSites.Broadcast, 1000, false)` (`:9-14`) — a one-second delay, not a coalesce:
every addition queues its own call, so three additions in one frame still send three packets a second later.
Filter the id before `ctx.Read`, as everywhere else.

### RPC Best Practices

- **Validate sender identity by stable ID, never by `PlayerIdentity` instance (LL-259).** Derive `GetId()` on both sides and compare values; a reference comparison silently rejects a valid sender and survives any transport change. If two or more transports reach the same receiver and fail identically — measured: three distinct transports failed the same way while the RX probe showed the RPC always arrived, because two shared guards compared instances (`sender != GetIdentity()` on the receiver and `GetIdentity() == stored identity` in the player lookup) — audit the shared guards/lookup before changing transport.

1. **Always check `ctx.Read()` return** — false means corrupted/truncated packet
2. **Always validate sender identity** on server side
3. **Use guaranteed=true for important state** changes, false for cosmetic updates
4. **ScriptRPC is consumed on Send** — `new ScriptRPC()` is fine, no delete needed
5. **RPC IDs must be unique** per mod — use a dedicated constant block (e.g., 20100-20199)
6. **Rate-limit client RPCs** — anti-spam cooldown on server side
7. **Resolve targets by NetworkID**, not by DeviceId or reference caching

**What rule 6 is worth, in packets.** The mod answers every settings request with the whole document: 13 settings
messages, a start marker, one message per custom zone and an end marker — so the cost of one client request is
`13 + 1 + zones + 1` RPCs, a few hundred on a large map (Moon: moonmisc/scripts/5_Mission/MoonAreas/MissionServer.c:3655-3672, :3797-3816). The client re-requests every 2 s until
its 14 groups have arrived, up to 10 times, so the normal path already repeats; nothing in the handler dedupes by
identity and nothing records that it already answered. Because the multiplier is the size of the document, gate a
push that big with (a) a per-identity cooldown, and (b) only answering a reader that asked. Do not add a
"sent this session" flag that refuses every later request: a client whose list arrived incomplete (its count
check on END failed, see `knowledge/script-network-limits.md`) must be able to ask again once the cooldown
has passed.

### Where an RPC lands, and what the server must check (DayZ 1.30.164289)

- `ScriptRPC.Send(Object target, int rpc_type, bool guaranteed, PlayerIdentity recipient = NULL)`: sent from a
  client it goes to the server; sent from the server with `recipient == NULL` it goes to **every** client. A
  `null` target makes it a global RPC handled by the game object instead of an entity. `Send` does not reset
  the buffer: calling it again resends the same data until `Reset()` (`scripts/3_Game/gameplay.c:104-117`).
- Two receivers. An entity gets `OnRPC(PlayerIdentity sender, int rpc_type, ParamsReadContext ctx)`
  (`scripts/3_Game/Entities/Object.c:860`, overridden in `EntityAI.c:3507`). The game gets the four-argument
  form with `Object target` (`scripts/3_Game/DayZGame.c:3142`), which forwards to the target's `OnRPC` when
  `target` is set. Read values in exactly the order they were written.
- Server-side checklist for a request handler, in this order: return unless this is the server; return on a
  `null` sender; find the acting `PlayerBase` from the sender identity, never from a value in the payload; return
  if that player is dead; before spawning a class name that came from a client, check it with
  `g_Game.IsKindOf(name, "Inventory_Base")` or a narrower parent (`scripts/3_Game/Global/Game.c:1437`, which
  walks `CfgVehicles` then `CfgAmmo` parents); check the distance between the player and the target; and
  apply a per-player cooldown (rule 6).

### Direction and authority at the single egress point

[source_verified] `Send(message, payload, recipient)` decides legality from the message type before it builds the
packet: the request verb is accepted only on a pure client (`IsClient()` and not `IsServer()`) and only with no
recipient, every other verb requires `IsServer()` and a non-null recipient, and all traffic leaves through one
`GetGame().RPC(null, id, packet, true, recipient)` (Moon: moonmisc/scripts/5_Mission/MoonAreas/AA_AreaAnnouncementRPC.c:27-53). The client receiver mirrors it: it returns
unless it is multiplayer, client-only and `sender == null`, so a packet that arrives carrying a player identity is
dropped and only server-originated pushes are accepted (Moon: moonmisc/scripts/5_Mission/MoonAreas/AA_AreaAnnouncementManager.c:553-558). That `sender == null` means "sent by the
server" is inferred from usage, not read from engine source: test it before building an anti-spoof gate on it.

### Server moves, client covers — in this order

[source_verified] A teleport is four steps and the ordering is the whole trick. (1) Server: send the cue,
`g_Game.RPCSingleParam(pb, RPC_TELEPORT, new Param1<bool>(true), true, pb.GetIdentity())`. (2) Client, on that RPC:
`ScreenFadeIn(0, "", FadeColors.BLACK, FadeColors.BLACK)`, plus a sound parented to the player. (3) Server:
`CallLater(Move, 300, false, pb, target)`, where `Move` is what finally calls `SetPosition` — the delay buys the black
screen. (4) Client, 4000 ms later: `ScreenFadeOut(1.5)`, skipped when the player is dead or unconscious, because
those own the black screen while they last (Moon: moonsdc/scripts/4_World/MoonPortalTeleport.c:139-152,
:171-197). UI fades are client-only: a fade called on the server does nothing.

### NetworkID Pattern

```
// Get NetworkID from entity
int netLow;
int netHigh;
m_Device.GetNetworkID(netLow, netHigh);

// Resolve entity from NetworkID
Object resolved = GetGame().GetObjectByNetworkId(netLow, netHigh);
EntityAI entity = EntityAI.Cast(resolved);
if (!entity)
    return;  // Entity no longer exists
```

---

### Single-ID string-dispatch RPC bus (RPCManager pattern)

An alternative to a growing `enum` of RPC IDs: register **one** high fixed RPC id on `DayZGame.Event_OnRPC`,
and dispatch by a **function-name string** written as the first param. Adding a networked verb = writing a
method whose name matches the string — no enum bookkeeping, no per-message ID. This is the classic
community "RPCManager" (Cj187-style); verified in the wild in SIBNIC's Gunner mod
(`vault 30_Research/sibnic-gunner`, `RPCManager_Gunner`).

```c
protected const int FRAMEWORK_RPC_ID = 1004258;   // one high, unlikely-to-collide id

class RPCManager_X
{
    protected Class m_InstanceClass;                       // the object holding the handler methods
    void RPCManager_X()  { GetDayZGame().Event_OnRPC.Insert(OnRPC); }
    void ~RPCManager_X() { GetDayZGame().Event_OnRPC.Remove(OnRPC); }
    void Reg_Class(Class instance) { m_InstanceClass = instance; }
    Class GetInstanceClass() { return m_InstanceClass; }

    void OnRPC(PlayerIdentity sender, Object target, int rpc_type, ParamsReadContext ctx)
    {
        if (rpc_type != FRAMEWORK_RPC_ID) return;
        Param1<string> fn = new Param1<string>("");
        if (!ctx.Read(fn)) return;
        auto callData = new Param3<ParamsReadContext,PlayerIdentity,Object>(ctx, sender, target);
        GetGame().GameScript.CallFunctionParams(GetRPCManager_X().GetInstanceClass(), fn.param1, NULL, callData);
    }

    void SendRPC(ref array<ref Param> params, bool guaranteed = false,
                 ref PlayerIdentity toIdentity = NULL, ref Object toTarget = NULL)
    {
        GetGame().RPC(toTarget, FRAMEWORK_RPC_ID, params, guaranteed, toIdentity);
    }
}
static ref RPCManager_X g_RPCManager_X;
static ref RPCManager_X GetRPCManager_X() { if (!g_RPCManager_X) g_RPCManager_X = new ref RPCManager_X; return g_RPCManager_X; }
```

Sender writes the function name as the leading param:
```c
ref array<ref Param> p = new array<ref Param>;
p.Insert(new Param1<string>("MyVerb_Client"));          // dispatch name
p.Insert(new Param2<PlayerBase,int>(player, seatIdx));  // payload the handler reads
GetRPCManager_X().SendRPC(p, true, identity);
```
Handler (a method on the registered instance, e.g. a `modded MissionGameplay` that called
`GetRPCManager_X().Reg_Class(this)` in its ctor):
```c
void MyVerb_Client(ref ParamsReadContext ctx, ref PlayerIdentity sender, ref Object target)
{
    Param2<PlayerBase,int> par = new Param2<PlayerBase,int>(NULL, 0);
    ctx.Read(par);
    // ... act on par.param1 / par.param2
}
```

**Trade-offs.** Pro: trivial to add verbs, one id, self-documenting names. Con: `CallFunctionParams` is a
string dispatch (typo = silent no-op — no compile check on the verb name), the single id can still collide
if two mods pick the same number (pick a random high one), and there's no side/authority gating baked in —
the handler must check `GetGame().IsServer()` / validate the sender itself (a `*_Server` verb must not
trust client-supplied entities). Fail-closed on unknown/invalid payloads (`G6`).

**Same one-id bus, but the payload carries its own protocol tag.** `AA_AreaAnnouncementRPC` uses one literal id
(`1094799952` = 0x41415250, ASCII `AARP`) and a mandatory first parameter, `Param2<string, int>`, holding
`"AreaAnnouncements.Settings/1"` and a message enum; `ReadMessage` refuses before touching the stream when `target`
is set or `rpcType` is not the id, then drops the packet when the protocol string differs or the message int falls
outside the enum, so a client running another build of the mod fails closed instead of leaving the
`ParamsReadContext` mid-stream (Moon: moonmisc/scripts/5_Mission/MoonAreas/AA_AreaAnnouncementRPC.c:22-75). Cost:
a 17-value enum and one string per packet, instead of self-naming verbs.

- **`Event_OnRPC` fires for ALL `rpc_type` on BOTH processes** (`3_game\dayzgame.c:991`; `Invoke` at `:3145` is before the `if (target)` at `:3149` and **outside** the `#ifndef SERVER` / `#ifndef NO_GUI` that guard the vanilla `switch` at `:3158-3159`). `Serializer.Read` **consumes the context even when the type does not match** — there is no rewind (`1_core\proto\serializer.c:56-64`). A subscriber that calls `ctx.Read` before checking its own `rpc_type` eats another handler's payload; the downstream handler (`CfgGameplayHandler.OnRPC`, `UndergroundAreaLoader.OnRPC`) then gets `false` and the symptom ("cfggameplay never arrives", stamina/lighting glitches) points away from the mod. [MEASURED IN-GAME 2026-08-17: `Read` with `Param1<int>` over a `Param1<T>` payload returned true (value 3); the subsequent correct-type `Read` returned false.] The correct pattern is vanilla's: filter **`rpc_type` AND side** before any read (`syncevents.c:13`). Vanilla can read unfiltered inside `UndergroundAreaLoader.OnRPC` only because it is called from the `case` that already filtered (`dayzgame.c:3147-3151`); a mod in `Event_OnRPC` has no such `case`.
- **Do NOT derive mod RPC IDs from `ERPCs.RPC_END`.** The enum contains **96 lines conditioned on `#ifdef DIAG_DEVELOPER`** (`3_game\enums\erpcs.c:110-205`) **before** `RPC_END` (`:225`), so its numeric value **differs between diag and retail builds**. A derived ID mismatches in a client-diag / server-retail pair and fails **silently**: the RPC is sent, nobody handles it, no error. Use fixed high literals (`const int` with hex is vanilla idiom: `1_core\constants.c:35`, `:63-72`). Supporting fact: the `switch` in `DayZGame.OnRPC` has **no `default:`**, so an unknown `rpc_type` produces no engine error.
- **Hooking `Event_OnRPC` does NOT require `modded class DayZGame`.** `Event_OnRPC` is `static` and accessed by class name — vanilla idiom: `DayZGame.MISSION_STATE_GAME` (`dayzplayerimplement.c:846`), `DayZGame.DeferredInit` (`ppemanager.c:83`) — which avoids collision with another mod that overrides `OnRPC`. The `Insert` must NOT copy vanilla's timing: `SyncEvents.RegisterEvents()` lives in the `MissionGameplay` constructor (`missiongameplay.c:82`), which is **client-side and late**; it can afford that because its RPCs fire in `ClientNew`. A document sent in `ClientPrepare` (`missionserver.c:337-343`) arrives **before** that mission exists and is lost without trace.

### Community Framework: module events and single-player RPC dispatch (CF 1.5.8 source)

Read from `Arkensor/DayZ-CommunityFramework@0763e7e` (2026-09-09, `config.cpp` version 1.5.8), paths under
`JM/CF/Scripts/`; not measured in game.

- Register a module with the class attribute `[CF_RegisterModule(MyModule)]` above its declaration; the
  attribute's constructor inserts the type into the module manager (`1_Core/CommunityFramework/Module/CF_RegisterModule.c:1-6`,
  used at `4_World/CommunityFramework/ModStorage/CF_ModStorageModule.c:6`).
- Every event handler takes `(Class sender, CF_EventArgs args)` and only fires after its `Enable...()` call in
  `OnInit()`. On `CF_ModuleCore` (`1_Core/CommunityFramework/Module/CF_ModuleCore.c:76-238`): `OnMissionStart`,
  `OnMissionFinish`, `OnMissionLoaded`, `OnUpdate`, `OnSettingsChanged`, `OnPermissionsChanged`,
  `OnWorldCleanup`, the `OnMPSession*` / `OnMPConnect*` events, `OnRespawn`, `OnLoginTime`, `OnLoginStatus`,
  `OnLogout`, `OnChat`. `OnUpdate` receives a `CF_EventUpdateArgs`; cast it and read `DeltaTime`
  (`1_Core/CommunityFramework/EventArgs/CF_EventUpdateArgs.c:1-7`). The mission keeps one instance and reuses it
  (`5_Mission/CommunityFramework/Mission/MissionBase.c:7`), so do not store it.
- `CF_ModuleWorld` adds the server-side client lifecycle (`4_World/CommunityFramework/Module/CF_ModuleWorld.c`):
  `OnInvokeConnect`, `OnInvokeDisconnect`, `OnClientNew`, `OnClientRespawn`, `OnClientReady`, `OnClientPrepare`,
  `OnClientReconnect`, `OnClientLogout`, `OnClientDisconnect` (fires when the player has left; no reconnect
  follows), `OnClientLogoutCancelled`, each with its `Enable...()` (`:3-101`).
- `SingleplayerExecutionType` only matters when one process is both server and client (offline, not
  multiplayer). There, `Server` runs the handler once as the server call, `Client` once as the client call, and
  `Both` runs it twice, server call first. In multiplayer the value is ignored: the server always handles,
  and clients always handle (`3_Game/CommunityFramework/RPC/RPCManager.c:8-13`, `:89-98`). `SendRPCs` does
  not support `Both` and logs a warning (`:142`, `:162-164`).

### `Event_OnRPC`: filter before the first context read (SP-338, added 2026-08-31)

The bus above is safe because it rejects the RPC id before `ctx.Read`. `ParamsReadContext` is a `Serializer` (`3_game\gameplay.c:15`), and a read consumes its stream even when the requested payload type is wrong; there is no seek or rewind (`1_core\proto\serializer.c:55-65`). `DayZGame.Event_OnRPC` receives every RPC on both processes (`3_game\dayzgame.c:3142-3156`), so the id and applicable side must be rejected before any read.

```c
// WRONG: this can consume another handler's payload.
Param1<string> payload = new Param1<string>("");
if (!ctx.Read(payload)) return;
if (rpc_type != MY_RPC_ID) return;

// RIGHT: filter id and side first, then touch ctx.
if (rpc_type != MY_RPC_ID) return;
if (GetGame().IsDedicatedServer()) return; // client-only handler; invert for server-only
Param1<string> safePayload = new Param1<string>("");
if (!ctx.Read(safePayload)) return;
```

Use `IsDedicatedServer()` / `!IsDedicatedServer()` for load-time side filters rather than relying on `IsClient()`. A wrong-order subscriber can break a different mod or a vanilla consumer with no warning; when multiple subscribers are wrong, load order decides which one consumes the stream first.

### Server mutations observed to replicate without custom NetSync (SP-338, added 2026-08-31)

The following results were measured from a dedicated server to an already connected client, with both peers alive for the mutation:

| Server call | Observed on connected client without custom NetSync | Verified declaration |
|---|---|---|
| `SetObjectMaterial(int, string)` | Yes | `3_game\entities\entityai.c:2884` |
| `SetObjectTexture(int, string)` | Yes | `3_game\entities\entityai.c:2881` |
| `SetAnimationPhase(string, float)` | Yes, including fractional phases | `3_game\entities\entity.c:15` |
| `SetPosition(vector)` | Yes | `3_game\entities\object.c:294` |
| `SetScale(float)` | **No** | `1_core\proto\enentity.c:448` |

Replicate scale explicitly, for example with `RegisterNetSyncVariableFloat` (`3_game\entities\entityai.c:2881` on 1.29.0.163451; `:2838` on 1.30.164014 Exp; `:2861` on 1.30.164289) [EXACT], then apply the synchronized value on the client. The argument is decimal digits and defaults to `1`. Raise it when values such as `1.25` must survive range quantization, or pass equal minimum and maximum values when the unbounded form is intended. Scale also affects collision: otherwise identical LFProbe boxes at scale `1` and `0.5` produced vertical ray distances of `0.2018 m` and `0.1018 m` (ratio `0.5045`).

Measured replication does not establish late-join reconstruction or behavior for map-placed objects; both remain unverified. Animation state is also model-specific: `Barrel_ColorBase` drives its two caps from the phase (`4_world\entities\itembase\barrel_colorbase.c:148-154`), and phase `0.5` exposed both in the LFProbe measurement. `GetAnimationPhase` immediately after a write also returned the previous value in that probe. Verify the target model and the required observation timing.

**Client-only visual writes get stomped (measured in game, DayZ 1.30.164014 Exp).** `SetObjectTexture` / `SetSimpleHiddenSelectionState` written only on the owning client are overwritten when the server re-forwards the object (measured once: on drop, the liquid returned to the config color while the display name stayed). The server must also write the visuals — but only when what is visible changes, keyed to the state that owns them — and the client re-applies them in `EEItemLocationChanged`. Vanilla precedent for server-written visuals: `SetObjectMaterial` in `ChemLight.CreateLight` carries the comment "must be server side!" (`4_world/entities/itembase/chemlight.c:68`, DayZ 1.30.164014 Exp). [EXACT]

### Derive continuous effects on the client from a clock

[source_verified] One RPC per phase change carries `(phase, durationMs, elapsedMs)`. The client rebuilds the local
clock with `m_Start = GetGame().GetTime() - elapsed` and computes `t = (now - m_Start) / duration` clamped to 0..1 —
`t` while the phase builds up, `1 - t` while it declines, a constant 1.0 while it holds — and drives its expensive
state (particles, darkness, sounds) from `t` on a 0.25 s client tick (Moon: moonsdc/scripts/5_Mission/MoonSDCEvent.c:165-173, :316-320, :390-406). Two properties come free: a late joiner starts
at the right point of the ramp because `elapsed` is absolute, and no frame timing is ever networked.

### A client mirror that heals itself

[source_verified] Three rules, all needed. (1) Every client-side phase carries its own expiry: the effective phase is
IDLE once `now - start` exceeds the phase's length plus a 15 s grace, so a lost update cannot leave a ring spinning or
a beam lit forever. (2) `ClientApply` returns early when the packet says nothing new — same phase, and a start within
2 s of the one it already has — so the periodic resync costs nothing. (3) The server re-sends **all** entries, IDLE
included, every 10 s and on both connect hooks; sending IDLE is what clears a stale visual (Moon: moonsdc/scripts/4_World/MoonDustGates.c:101-132, moonsdc/scripts/5_Mission/MoonDustGatesServer.c:8, :34-53, :126-135).
The same shape applies to one-shot cues: the activation sound plays only when the phase is younger than 3 s, so a
player who joins mid-window gets no cue for an event he never saw start.

### Resend world state on both connect paths

[source_verified] A global (not per-player) state — one `bool` member on the mission — is re-emitted to everyone on every
change and to each player on join, from two hooks: `InvokeOnConnect(player, identity)` and
`OnClientReconnectEvent(identity, player)`. The mod's own comment gives the reason: vanilla's reconnect path does not
call `InvokeOnConnect`, so one hook alone leaves a reconnecting player on the default state (Moon: moonfall/scripts/5_Mission/MoonfallTrigger.c:9, :221-229). Send it to the player entity with that player's identity
and filter `rpc_type` before `ctx.Read` on the client (Moon: moonfall/scripts/4_World/MoonfallState.c:1-31). Not
measured: that vanilla really skips `InvokeOnConnect` on reconnect is the author's claim — one in-game test settles it.

### Pack continuous input into one int, then heartbeat it

[source_verified] Quantize each axis to 0..20 (`Math.Round(Math.Clamp(v, -1, 1) * 10) + 10`) and pack base 32:
`fwd + side*32 + yaw*1024 + climb*32768`, plus bit 20 for a button; the neutral packet is then a constant, so "no
input" is one comparison (Moon: moonltv1/scripts/4_World/LTV1.c:1024-1065). The client sends from `OnInput` only
when the packed value changes **or** every 0.5 s — the heartbeat is what lets the server notice a silent client (same
file, :1078-1085). On the server: reject unless the driver's `GetIdentity().GetId()` equals the sender's, record the
receive time, and in the physics step force the neutral packet once `GetTickTime() - m_InRecvT` exceeds 1.5 s in
multiplayer, so a crashed or lagging client's vehicle stops instead of flying on its last order (same file,
:1095-1119 and :1359-1364).

---

## Persistence (OnStoreSave / OnStoreLoad)

Entities with persistence enabled save/load data across server restarts.

### Saving

```
override void OnStoreSave(ParamsWriteContext ctx)
{
    super.OnStoreSave(ctx);

    // Write in EXACT same order as OnStoreLoad reads
    ctx.Write(m_PoweredNet);
    ctx.Write(m_FilterJSON);
    ctx.Write(m_LinkedContainerLow);
    ctx.Write(m_LinkedContainerHigh);
}
```

### Loading

```
override bool OnStoreLoad(ParamsReadContext ctx, int version)
{
    if (!super.OnStoreLoad(ctx, version))
        return false;

    // Read in EXACT same order as OnStoreSave writes
    if (!ctx.Read(m_PoweredNet))
        return false;

    if (!ctx.Read(m_FilterJSON))
        return false;

    if (!ctx.Read(m_LinkedContainerLow))
        return false;

    if (!ctx.Read(m_LinkedContainerHigh))
        return false;

    return true;
}
```

### Version Management

When you add new persisted fields, you MUST handle the version transition:

```
override bool OnStoreLoad(ParamsReadContext ctx, int version)
{
    if (!super.OnStoreLoad(ctx, version))
        return false;

    // Original fields (v1)
    if (!ctx.Read(m_PoweredNet))
        return false;

    // New field added in v2
    if (version >= 2)
    {
        if (!ctx.Read(m_NewField))
            return false;
    }
    else
    {
        m_NewField = DEFAULT_VALUE;  // sensible default for old saves
    }

    return true;
}
```

**Critical**: If you change the persist format without version handling,
all existing entities with old data will fail to load → entity corruption.
On LFPowerGrid we do save wipes for major schema changes (v3+, no migrators).

### Persistence Config

In config.cpp, entities must declare `storageCategory`:
```
class LF_MyDevice: Inventory_Base
{
    scope = 2;
    storageCategory = 1;  // enables persistence
};
```

---

## Side Detection During Load

DayZ has a loading phase where side-detection functions return unexpected values:

| Function | During load | After load |
|---|---|---|
| `GetGame().IsServer()` | **true** even on client | true on server |
| `GetGame().IsClient()` | **unreliable** on client (not guaranteed true during load; see rules 19-20) | true on client |
| `GetGame().IsDedicatedServer()` | false on client (correct!) | false on client |
| `GetGame().IsMultiplayer()` | true (correct) | true |

**Rule**: Always use `GetGame().IsDedicatedServer()` for server-side checks,
and `!GetGame().IsDedicatedServer()` for client-side checks.

Exception: If you need to support offline/singleplayer mode, `IsServer()` is
correct (it returns true in singleplayer where the client IS also the server).

---

## File I/O

Enforce Script provides limited file operations:

```
// JSON serialization (typed)
JsonFileLoader<MyClass>.JsonLoadFile(path, myInstance);
JsonFileLoader<MyClass>.JsonSaveFile(path, myInstance);

// File existence check
bool exists = FileExist(path);

// Copy and delete (no rename!)
CopyFile(srcPath, dstPath);
DeleteFile(path);

// Directory operations
MakeDirectory(dirPath);
```

### JSON file helpers return status (SP-136, added 2026-08-31)

Treat the `JsonLoadFile` / `JsonSaveFile` calls in the preceding snippet as legacy API examples only, not as a recommendation for new code. Use `JsonFileLoader<T>.LoadFile(string filename, out T data, out string errorMessage)` and check both its `bool` result and error text. The legacy helpers return `void` and cannot signal failure. JSON file I/O is synchronous and blocks the main thread; never call it from `OnUpdate()`.

**There is no `RenameFile`** in Enforce Script. Use CopyFile + DeleteFile.

**Atomic save pattern** (battle-tested):
1. Write to `.tmp`
2. Verify `.tmp` is readable (optional, controlled by setting)
3. Backup existing file to `.bak`
4. CopyFile `.tmp` → target
5. DeleteFile `.tmp`
6. On load: if target missing but `.bak` exists → restore from backup
