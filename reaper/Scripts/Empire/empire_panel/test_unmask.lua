-- lua5.4 empire_panel/test_unmask.lua (from reaper/Scripts/Empire)
package.path = "empire_panel/?.lua;" .. package.path

-- A REAPER just real enough to turn the modes on and off.
local tracks, ext, console = {}, {}, nil
local function T(name, o)
  o = o or {}
  local t = { name = name, parent = o.parent, fx = {}, sends = {}, recv = {}, val = { B_MUTE = 0, I_NCHAN = o.nchan or 2,
    C_MAINSEND_NCH = 0, I_FOLDERDEPTH = o.folder and 1 or 0 }, ext = o.ext or {}, items = o.items or {}, inst = o.inst }
  for _, f in ipairs(o.fx or {}) do t.fx[#t.fx + 1] = { f, p = {}, pins = { [0] = { 1 << 14, 2 }, [1] = { 1, 1 << 15 } } } end
  tracks[#tracks + 1] = t
  return t
end
local master = { name = "MASTER", fx = {}, ext = {}, val = {} }
reaper = setmetatable({
  GetMasterTrack = function() return master end,
  TrackFX_GetFXName = function(t, fx) return true, t.fx[fx + 1][1] end,
  TrackFX_GetOffline = function(t, fx) return t.fx[fx + 1].offline == true end,
  TrackFX_SetOffline = function(t, fx, v) t.fx[fx + 1].offline = v end,
  TrackFX_GetFXGUID = function(t, fx) return "{fx" .. tostring(t.fx[fx + 1]):sub(8) .. "}" end,
  CountTracks = function() return #tracks end,
  GetTrack = function(_, i) return tracks[i + 1] end,
  GetParentTrack = function(t) return t.parent end,
  GetTrackGUID = function(t) return "{" .. t.name .. "}" end,
  GetSetMediaTrackInfo_String = function(t, k, v, set)
    if k == "P_NAME" then return true, t.name end
    if set then t.ext[k] = v end
    return true, t.ext[k] or ""
  end,
  GetMediaTrackInfo_Value = function(t, k) return t.val[k] end,
  SetMediaTrackInfo_Value = function(t, k, v) t.val[k] = v end,
  TrackFX_GetInstrument = function(t) return t.inst and 0 or -1 end,
  CountTrackMediaItems = function(t) return #t.items end,
  GetTrackMediaItem = function(t, i) return t.items[i + 1] end,
  GetActiveTake = function(item) return item end,
  GetMediaItemInfo_Value = function(item) return item.muted and 1 or 0 end,
  GetSetMediaItemTakeInfo_String = function(item) return true, item.name end,
  TakeIsMIDI = function(item) return item.notes ~= nil end,
  MIDI_CountEvts = function(item) return true, #item.notes end,
  MIDI_GetNote = function(item, n) return true, false, false, 0, 0, 0, item.notes[n + 1], 100 end,
  GetTrackNumSends = function(t, cat) return cat == -1 and #t.recv or #t.sends end,
  GetTrackSendInfo_Value = function(t, _, i, k) return t.recv[i + 1][k] end,
  SetTrackSendInfo_Value = function(t, _, i, k, v) t.sends[i + 1][k] = v end,
  CreateTrackSend = function(from, to)
    local s = { P_SRCTRACK = from, to = to }
    from.sends[#from.sends + 1] = s
    to.recv[#to.recv + 1] = s
    return #from.sends - 1
  end,
  RemoveTrackSend = function(t, _, i)
    local s = table.remove(t.recv, i + 1)
    for k, x in ipairs(s.P_SRCTRACK.sends) do if x == s then table.remove(s.P_SRCTRACK.sends, k) break end end
  end,
  TrackFX_GetCount = function(t) return #t.fx end,
  TrackFX_GetIOSize = function() return 0, 2, 2 end,
  TrackFX_GetPinMappings = function(t, fx, out, pin) return t.fx[fx + 1].pins[out][pin + 1], 0 end,
  TrackFX_SetPinMappings = function(t, fx, out, pin, low) t.fx[fx + 1].pins[out][pin + 1] = low end,
  TrackFX_AddByName = function(t, name)
    t.fx[#t.fx + 1] = { name, p = {}, pins = { [0] = { 1, 2 }, [1] = { 1, 2 } } }
    return #t.fx - 1
  end,
  TrackFX_Delete = function(t, fx) table.remove(t.fx, fx + 1) end,
  TrackFX_GetNamedConfigParm = function(t, fx) return true, t.fx[fx + 1].renamed or "" end,
  TrackFX_SetNamedConfigParm = function(t, fx, _, v) t.fx[fx + 1].renamed = v end,
  TrackFX_SetParam = function(t, fx, p, v) t.fx[fx + 1].p[p] = v end,
}, { __index = function(_, k) error("no fake for reaper." .. k) end })

local U = require("unmask")
local failed = 0
local function check(name, got, want)
  if got ~= want then
    failed = failed + 1
    print("FAIL " .. name .. ": got " .. tostring(got) .. ", want " .. tostring(want))
  end
end

local function role(name, parents, o)
  o = o or {}
  return U.role({ name = name, parents = parents or {}, instrument = o.inst, kit = o.kit, clips = o.clips or {} })
end
check("war drums on Kontakt are drums", role("War Drums", { "SYNTHS" }, { inst = true }), "drums")
check("orchestra", role("Orchestra", { "SYNTHS" }, { inst = true }), "synth")
check("bass guitar is bass", role("Bass Guitar", { "BASS" }), "bass")
check("a guide under another name, by its clips", role("Arp", { "SYNTHS" }, { inst = true, clips = { "Rage Guitar C: gallop" } }), "guide")
check("an arp is a synth", role("Arp", { "SYNTHS" }, { inst = true, clips = { "Hook Arp A" } }), "synth")
check("guitars recorded on the bus", role("GUITARS", {}, {}), "guitar")
check("MIDI Guitar in GUITARS is a guitar", role("MIDI Guitar", { "GUITARS" }, { inst = true }), "guitar")
check("kit child", role("Kick 3/4", { "Superior Drummer Kit", "DRUMS" }), "drums")
check("lead", role("Lead", { "SYNTHS" }, { inst = true }), "lead")
check("drone", role("Drone", { "DRONES" }, { inst = true }), "drone")
check("vocal", role("Lead Vox", { "VOCALS" }), "vocal")

check("high-pass sits under the lowest note", U.highpass(60, "synth"), 196)
check("never over 250", U.highpass(100, "synth"), 250)
check("a low part still loses its rumble", U.highpass(37, "synth"), 80)
check("a drone keeps its low end", U.highpass(25, "drone"), 30)

-- A Greater Purpose, as the sketch builds it
local drums = T("DRUMS", { folder = true })
local sd = T("Superior Drummer Kit", { folder = true, parent = drums })
local sd_main = T("Drums", { parent = sd, inst = true, nchan = 16, ext = { ["P_EXT:empire_drums"] = "Superior Drummer Kit" } })
local kick, snare = T("Kick 3/4", { parent = sd }), T("Snare 5/6", { parent = sd })
reaper.CreateTrackSend(sd_main, kick); reaper.CreateTrackSend(sd_main, snare)
local bass_bus = T("BASS", { folder = true })
local bass = T("Bass", { parent = bass_bus, inst = true, fx = { "Diva" } })
local synths = T("SYNTHS", { folder = true })
local war = T("War Drums", { parent = synths, inst = true, fx = { "Kontakt" }, items = { { name = "x", notes = { 37 } } } })
local arp = T("Arp", { parent = synths, inst = true, items = { { name = "Rage Guitar C", notes = { 40 } } } })
local orch = T("Orchestra", { parent = synths, inst = true, items = { { name = "Rage Orchestra A", notes = { 60 } } } })
local lead = T("Lead", { parent = synths, inst = true, items = { { name = "Lead", notes = { 73 } } } })
local gtr = T("GUITARS", { items = { { name = "take 1" } } })
local fxbus = T("FX", { folder = true })
local verb = T("Verb Long", { parent = fxbus }); reaper.CreateTrackSend(lead, verb)

local function fx_of(t, mode)
  for _, f in ipairs(t.fx) do if f.renamed == mode then return f end end
end
local kick_sends = #kick.sends

local notes, count, primary = U.unmask_on(sd_main)
check("the kit chosen is primary", primary, sd)
check("nothing on the primary kick", fx_of(kick, U.UNMASK), nil)
check("bass ducks its low end", fx_of(bass, U.UNMASK).p[5], -5)
check("bass ducks under the kick only", #bass.recv, 1)
check("on channels 15/16", bass.recv[1].I_DSTCHAN, 14)
check("bass has room for the key", bass.val.I_NCHAN, 16)
check("the key isn't heard", bass.val.C_MAINSEND_NCH, 2)
check("plugins already there don't see the key", bass.fx[1].pins[0][1] | bass.fx[1].pins[1][2], 0)
check("and keep their own channels", bass.fx[1].pins[0][2], 2)
check("war drums duck under kick and snare", #war.recv, 2)
check("war drums aren't high-passed", fx_of(war, U.UNMASK).p[0], nil)
check("orchestra dips", fx_of(orch, U.UNMASK).p[2], -3)
check("orchestra high-pass", fx_of(orch, U.UNMASK).p[0], 196)
check("the lead keeps its midrange", fx_of(lead, U.UNMASK).p[2], nil)
check("guitars untouched", #gtr.fx, 0)
check("returns untouched", #verb.fx, 0)
check("on", U.is_on(U.UNMASK), true)

master.fx[1] = { "VST3: LANDR Mastering Pro (LANDR)", p = {} }
local bus = T("BUSX", { fx = { "VST3: Curves Resolve Stereo (Waves)" } })
bus.fx[1].offline = true -- you took it offline yourself
U.tracking_on()
check("LANDR goes offline", master.fx[1].offline, true)
check("tracking turns drums down", fx_of(kick, U.TRACKING).p[4], -4)
check("and war drums once", fx_of(war, U.TRACKING).p[4], -4)
check("and scoops synths", fx_of(orch, U.TRACKING).p[2], -6)
check("guide muted", arp.val.B_MUTE, 1)
check("guitar left alone", #gtr.fx, 0)
U.off(U.TRACKING)
check("guide back", arp.val.B_MUTE, 0)
check("LANDR back online", master.fx[1].offline, false)
check("one you took offline stays offline", bus.fx[1].offline, true)
check("tracking off leaves unmask on", U.is_on(U.UNMASK) and not U.is_on(U.TRACKING), true)
arp.val.B_MUTE = 1
U.tracking_on(); U.off(U.TRACKING)
check("a guide you muted stays muted", arp.val.B_MUTE, 1)

U.off(U.UNMASK)
check("off", U.is_on(U.UNMASK), false)
check("bass back to 2 channels", bass.val.I_NCHAN, 2)
check("bass main send back", bass.val.C_MAINSEND_NCH, 0)
check("key sends gone", #bass.recv + #war.recv, 0)
check("kick's own sends kept", #kick.sends, kick_sends)
check("instrument kept", #bass.fx, 1)
check("kit outputs still wired", #kick.recv + #snare.recv, 2)

check("a kit's output track is drums by its folder", role("Low Boom 5/6", { "War Drums", "SYNTHS" }), "drums")
local ob = { { name = "Drums", source = true, role = "drums", up = {} }, { name = "War Drums", source = true, role = "drums", up = {} } }
check("oblivion's war drums are primary by default", U.primary(ob, U.kits(ob)).root, 2)
U.unmask_on(war)
check("choosing the war drums (the default too) makes the other kit duck", fx_of(sd, U.UNMASK).p[7], -4)
check("bass follows the chosen kit", bass.recv[1].P_SRCTRACK, war)
U.off(U.UNMASK)

if failed > 0 then os.exit(1) end
print("ok")
