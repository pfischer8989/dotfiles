-- What Empire Unmask and Empire Tracking Mode do to a project. The first half decides
-- and knows nothing of REAPER, so test_unmask.lua can run it; the second half
-- puts the decisions on the tracks and takes them off again.
--
-- Everything either mode does is in one small plugin of its own per track, named after
-- the mode, so turning a mode off is deleting those. Faders are never touched.

local M = {}
local latency = require("latency")

M.UNMASK, M.TRACKING = "Empire Unmask", "Empire Tracking"

local BUSES = { DRUMS = "drums", PERCUSSION = "drums", BASS = "bass", GUITARS = "guitar", SYNTHS = "synth",
  DRONES = "drone", SAMPLES = "other", SFX = "other", VOCALS = "vocal" }

local function has(text, ...)
  for _, word in ipairs({ ... }) do
    if text:find(word, 1, true) then return true end
  end
  return false
end

-- What a track is, from its name, its clips' parts and the bus it's in. t = { name=,
-- parents = { near to far, names }, instrument = plays an instrument, kit = drum kit,
-- clips = { clip names } }. A song's own name for a track beats the bus it's in:
-- "War Drums" on Kontakt is in SYNTHS, and is drums.
function M.role(t)
  local name = t.name:lower()
  local bus = BUSES[t.name]
  for _, parent in ipairs(t.parents) do bus = bus or BUSES[parent] end
  local guitar_clips = #t.clips > 0
  for _, clip in ipairs(t.clips) do guitar_clips = guitar_clips and has(clip:lower(), "guitar", "gtr") end
  local guitar = has(name, "guitar", "gtr")
  if t.kit then return "drums" end
  if has(name, "bass") and not has(name, "bassoon") then return "bass" end
  if t.instrument and (guitar or guitar_clips) and bus ~= "guitar" then return "guide" end
  if guitar or bus == "guitar" then return "guitar" end
  if bus == "drums" or has(name, "drum", "perc", "kick", "snare") then return "drums" end
  for _, parent in ipairs(t.parents) do
    if has(parent:lower(), "drum", "perc", "kit") then return "drums" end -- a kit's output tracks
  end
  if bus == "bass" then return "bass" end
  if bus == "vocal" or has(name, "vox", "vocal") then return "vocal" end
  if bus == "drone" or has(name, "drone") then return "drone" end
  if has(name, "lead", "hook", "counter") then return "lead" end
  if bus == "other" then return "other" end
  return "synth"
end

local function starts(name, word) return name:lower():sub(1, #word) == word end

-- The drum kits in a list of tracks (each with index-valued `up` = parents near to far):
-- { root = index, members = { indices }, kick=, snare= }. A kit is everything under the
-- outermost folder that isn't a bus.
function M.kits(tracks)
  local by_root, order = {}, {}
  for i, t in ipairs(tracks) do
    if t.source and t.role == "drums" then
      local root = i
      for _, p in ipairs(t.up) do
        if not BUSES[tracks[p].name] then root = p end
      end
      local kit = by_root[root]
      if not kit then
        kit = { root = root, members = {} }
        by_root[root] = kit
        order[#order + 1] = kit
      end
      kit.members[#kit.members + 1] = i
      if starts(t.name, "kick") then kit.kick = kit.kick or i end
      if starts(t.name, "snare") then kit.snare = kit.snare or i end
      if t.name == "Drums" or tracks[root].name == "Drums" then kit.named = true end
      local names = (t.name .. " " .. tracks[root].name):lower()
      if has(names, "oblivion", "war drum") then kit.oblivion = true end
    end
  end
  return order
end

-- The kit the others make room for: the one chosen, else Oblivion Drums (CognitionHertz's
-- war drums, usually a part called War Drums), else the one that looks most like a whole
-- kit. chosen is a track index.
function M.primary(tracks, kits, chosen)
  if chosen then
    for _, kit in ipairs(kits) do
      if kit.root == chosen then return kit end
      for _, i in ipairs(kit.members) do if i == chosen then return kit end end
    end
  end
  local best, best_score = nil, -1
  for _, kit in ipairs(kits) do
    local score = (kit.kick and 2 or 0) + (kit.snare and 1 or 0) + (kit.named and 1 or 0) + (kit.oblivion and 8 or 0)
    if score > best_score then best, best_score = kit, score end
  end
  return best
end

-- A high-pass that clears what's under a track's lowest note and leaves the note.
function M.highpass(lowest, role)
  if role == "drone" then
    if not lowest then return 30 end
    return math.floor(math.max(30, math.min(60, 440 * 2 ^ ((lowest - 69) / 12) * 0.75)))
  end
  local hz = lowest and 440 * 2 ^ ((lowest - 69) / 12) * 0.75 or 110
  return math.floor(math.max(80, math.min(250, hz)) + 0.5)
end

-- Unmask: { { track=index, set={...}, keys={indices} }, ... } and the primary kit.
-- Bass ducks under the primary kick, the other kits duck while the primary plays and
-- are whole when it doesn't, and everything else gives up low end and some midrange.
function M.unmask_plan(tracks, chosen)
  local out = {}
  local kits = M.kits(tracks)
  local primary = M.primary(tracks, kits, chosen)
  local kick = primary and (primary.kick or primary.root)
  for _, kit in ipairs(kits) do
    if kit ~= primary then
      local keys = { kick }
      if primary.snare then keys[#keys + 1] = primary.snare end
      out[#out + 1] = { track = kit.root, set = { low_duck = -9, low_hz = 150, duck = -4, release = 120 }, keys = keys }
    end
  end
  for i, t in ipairs(tracks) do
    if t.source then
      if t.role == "bass" and kick then
        out[#out + 1] = { track = i, set = { low_duck = -5, low_hz = 120, release = 80 }, keys = { kick } }
      elseif t.role == "synth" then
        out[#out + 1] = { track = i, set = { highpass = M.highpass(t.lowest, t.role), dip = -3 } }
      elseif t.role == "lead" or t.role == "drone" then
        out[#out + 1] = { track = i, set = { highpass = M.highpass(t.lowest, t.role) } }
      end
    end
  end
  return out, primary
end

-- Tracking: what to turn down so a guitar being recorded can be heard, and the MIDI
-- guitar guides to mute. No sends, so no synth has to play live through the buffer.
local TRACKING = {
  drums = { level = -4 }, bass = { level = -2 }, vocal = { level = -3 }, other = { level = -4 },
  synth = { level = -5, dip = -6, dip_q = 0.4 }, lead = { level = -5, dip = -6, dip_q = 0.4 },
  drone = { level = -6, dip = -6, dip_q = 0.4 },
}

function M.tracking_plan(tracks)
  local out, mute = {}, {}
  for i, t in ipairs(tracks) do
    if t.source then
      if t.role == "guide" then
        mute[#mute + 1] = i
      elseif TRACKING[t.role] then
        out[#out + 1] = { track = i, set = TRACKING[t.role] }
      end
    end
  end
  return out, mute
end

-- ---------------------------------------------------------------- in REAPER

local R = reaper
local FX = "JS: Empire/empire_unmask.jsfx"
local SLIDER = { highpass = 0, dip_hz = 1, dip = 2, dip_q = 3, level = 4, low_duck = 5, low_hz = 6, duck = 7, release = 8 }
local KEY_CHANNEL, CHANNELS = 14, 16 -- channels 15/16, from 0

local function text(track, what, value)
  local _, s = R.GetSetMediaTrackInfo_String(track, what, value or "", value ~= nil)
  return s
end

local function read(path)
  local f = io.open(path, "rb")
  if not f then return nil end
  local s = f:read("a")
  f:close()
  return s
end

-- Copies the plugin to where REAPER looks for it, when it's missing or older.
function M.install(here)
  local want = read(here .. "/effects/empire_unmask.jsfx")
  local dir = R.GetResourcePath() .. "/Effects/Empire"
  if want and read(dir .. "/empire_unmask.jsfx") ~= want then
    R.RecursiveCreateDirectory(dir, 0)
    local f = assert(io.open(dir .. "/empire_unmask.jsfx", "wb"))
    f:write(want)
    f:close()
  end
end

-- The lowest note a track really uses: a twentieth of its notes may be lower.
local function lowest_note(pitches)
  if #pitches == 0 then return nil end
  table.sort(pitches)
  return pitches[math.max(1, math.floor(#pitches * 0.05))]
end

function M.read_tracks()
  local tracks, index = {}, {}
  for i = 1, R.CountTracks(0) do
    local track = R.GetTrack(0, i - 1)
    index[track] = i
    local t = { track = track, name = text(track, "P_NAME"), parents = {}, up = {}, clips = {}, source = false }
    t.instrument = R.TrackFX_GetInstrument(track) >= 0
    t.kit = text(track, "P_EXT:empire_drums") ~= ""
    local parent, in_fx = R.GetParentTrack(track), false
    while parent do
      t.parents[#t.parents + 1] = text(parent, "P_NAME")
      t.up[#t.up + 1] = index[parent]
      in_fx = in_fx or text(parent, "P_NAME") == "FX"
      parent = R.GetParentTrack(parent)
    end
    local pitches, live = {}, 0
    for k = 0, R.CountTrackMediaItems(track) - 1 do
      local item = R.GetTrackMediaItem(track, k)
      local take = R.GetActiveTake(item)
      if R.GetMediaItemInfo_Value(item, "B_MUTE") == 0 and take then
        live = live + 1
        local _, name = R.GetSetMediaItemTakeInfo_String(take, "P_NAME", "", false)
        t.clips[#t.clips + 1] = name
        if R.TakeIsMIDI(take) then
          local _, notes = R.MIDI_CountEvts(take)
          for n = 0, notes - 1 do
            local _, _, _, _, _, _, pitch = R.MIDI_GetNote(take, n)
            pitches[#pitches + 1] = pitch
          end
        end
      end
    end
    t.lowest = lowest_note(pitches)
    local folder = R.GetMediaTrackInfo_Value(track, "I_FOLDERDEPTH") == 1
    local sounding = t.instrument or live > 0 or R.GetTrackNumSends(track, -1) > 0
    t.source = sounding and not folder and not in_fx and t.name:sub(1, 4) ~= "VCA " and t.name ~= "Reference"
    t.role = M.role(t)
    tracks[i] = t
  end
  return tracks
end

local function each_track(f)
  for i = 0, R.CountTracks(0) - 1 do f(R.GetTrack(0, i)) end
end

local function find_fx(track, mode)
  for fx = R.TrackFX_GetCount(track) - 1, 0, -1 do
    local _, name = R.TrackFX_GetNamedConfigParm(track, fx, "renamed_name")
    if name == mode then return fx end
  end
end

function M.is_on(mode)
  local on = false
  each_track(function(track)
    on = on or find_fx(track, mode) ~= nil
      or (mode == M.TRACKING and (text(track, "P_EXT:empire_tracking") ~= "" or text(track, "P_EXT:empire_offline") ~= ""))
  end)
  if mode == M.TRACKING then
    local _, master = R.GetSetMediaTrackInfo_String(R.GetMasterTrack(0), "P_EXT:empire_offline", "", false)
    on = on or master ~= ""
  end
  return on
end

-- The key channels pass the plugins already on the track by.
local function clear_channels(track)
  local bits = (1 << KEY_CHANNEL) | (1 << (KEY_CHANNEL + 1))
  for fx = 0, R.TrackFX_GetCount(track) - 1 do
    local _, ins, outs = R.TrackFX_GetIOSize(track, fx)
    for is_out, pins in pairs({ [0] = ins or 0, [1] = outs or 0 }) do
      for pin = 0, pins - 1 do
        local low, high = R.TrackFX_GetPinMappings(track, fx, is_out, pin)
        if low & bits ~= 0 then R.TrackFX_SetPinMappings(track, fx, is_out, pin, low & ~bits, high) end
      end
    end
  end
end

-- Sends the keys to a track's channels 15/16. False when the track uses those itself.
local function add_keys(track, keys)
  local channels = R.GetMediaTrackInfo_Value(track, "I_NCHAN")
  if channels >= CHANNELS then return false end
  local guids = {}
  text(track, "P_EXT:empire_unmask", "") -- nothing to undo until the sends are in
  local main = R.GetMediaTrackInfo_Value(track, "C_MAINSEND_NCH")
  R.SetMediaTrackInfo_Value(track, "I_NCHAN", CHANNELS)
  R.SetMediaTrackInfo_Value(track, "C_MAINSEND_NCH", 2)
  for _, key in ipairs(keys) do
    local s = R.CreateTrackSend(key, track)
    R.SetTrackSendInfo_Value(key, 0, s, "I_SRCCHAN", 0)
    R.SetTrackSendInfo_Value(key, 0, s, "I_DSTCHAN", KEY_CHANNEL)
    R.SetTrackSendInfo_Value(key, 0, s, "I_SENDMODE", 3) -- after its plugins, before its fader
    R.SetTrackSendInfo_Value(key, 0, s, "I_MIDIFLAGS", 31) -- no MIDI
    R.SetTrackSendInfo_Value(key, 0, s, "D_VOL", 1)
    guids[#guids + 1] = R.GetTrackGUID(key)
  end
  clear_channels(track)
  text(track, "P_EXT:empire_unmask", string.format("nchan=%d;mainsend=%d;keys=%s", math.floor(channels),
    math.floor(main), table.concat(guids, ",")))
  return true
end

-- Takes a mode off every track of the open project.
function M.off(mode)
  if mode == M.TRACKING then latency.restore() end
  each_track(function(track)
    for fx = R.TrackFX_GetCount(track) - 1, 0, -1 do
      local _, name = R.TrackFX_GetNamedConfigParm(track, fx, "renamed_name")
      if name == mode then R.TrackFX_Delete(track, fx) end
    end
    if mode == M.TRACKING and text(track, "P_EXT:empire_tracking") == "muted" then
      R.SetMediaTrackInfo_Value(track, "B_MUTE", 0)
      text(track, "P_EXT:empire_tracking", "")
    end
    local state = mode == M.UNMASK and text(track, "P_EXT:empire_unmask") or ""
    if state ~= "" then
      local keys = {}
      for guid in (state:match("keys=(.*)$") or ""):gmatch("[^,]+") do keys[guid] = true end
      for i = R.GetTrackNumSends(track, -1) - 1, 0, -1 do
        local source = R.GetTrackSendInfo_Value(track, -1, i, "P_SRCTRACK")
        if source and keys[R.GetTrackGUID(source)]
          and R.GetTrackSendInfo_Value(track, -1, i, "I_DSTCHAN") == KEY_CHANNEL then
          R.RemoveTrackSend(track, -1, i)
        end
      end
      R.SetMediaTrackInfo_Value(track, "I_NCHAN", tonumber(state:match("nchan=(%d+)")) or 2)
      R.SetMediaTrackInfo_Value(track, "C_MAINSEND_NCH", tonumber(state:match("mainsend=(%d+)")) or 0)
      text(track, "P_EXT:empire_unmask", "")
    end
  end)
end

local function apply(tracks, plan, mode, notes)
  for _, p in ipairs(plan) do
    local t = tracks[p.track]
    local key_tracks
    for _, k in ipairs(p.keys or {}) do
      key_tracks = key_tracks or {}
      key_tracks[#key_tracks + 1] = tracks[k].track
    end
    local keyed = key_tracks and add_keys(t.track, key_tracks)
    if p.keys and not keyed then
      notes[#notes + 1] = t.name .. ": left alone, it uses 16 channels already"
    else
      local fx = R.TrackFX_AddByName(t.track, FX, false, -1)
      if fx < 0 then error("REAPER can't find the Empire Unmask plugin; restart REAPER and try again") end
      R.TrackFX_SetNamedConfigParm(t.track, fx, "renamed_name", mode)
      for name, value in pairs(p.set) do R.TrackFX_SetParam(t.track, fx, SLIDER[name], value) end
      local said = {}
      for _, name in ipairs({ "highpass", "dip", "level", "low_duck", "duck" }) do
        if p.set[name] then said[#said + 1] = name:gsub("_", " ") .. " " .. p.set[name] end
      end
      local keys = {}
      for _, k in ipairs(p.keys or {}) do keys[#keys + 1] = tracks[k].name end
      notes[#notes + 1] = string.format("%s (%s): %s%s", t.name, t.role, table.concat(said, ", "),
        #keys > 0 and " under " .. table.concat(keys, " and ") or "")
    end
  end
end

-- Turns Unmask on. chosen is the track of the kit to make primary, or nil. Returns
-- lines saying what it did.
function M.unmask_on(chosen)
  local tracks = M.read_tracks()
  local chosen_index
  for i, t in ipairs(tracks) do if t.track == chosen then chosen_index = i end end
  local plan, primary = M.unmask_plan(tracks, chosen_index)
  local notes = {}
  if primary then notes[1] = "Primary kit: " .. tracks[primary.root].name end
  apply(tracks, plan, M.UNMASK, notes)
  return notes, #plan, primary and tracks[primary.root].track
end

function M.tracking_on()
  local tracks = M.read_tracks()
  local plan, mute = M.tracking_plan(tracks)
  local notes = {}
  apply(tracks, plan, M.TRACKING, notes)
  for _, i in ipairs(mute) do
    local track = tracks[i].track
    if R.GetMediaTrackInfo_Value(track, "B_MUTE") == 0 then
      R.SetMediaTrackInfo_Value(track, "B_MUTE", 1)
      text(track, "P_EXT:empire_tracking", "muted")
      notes[#notes + 1] = tracks[i].name .. ": muted (guitar guide)"
    end
  end
  local parked = latency.park(true)
  for _, name in ipairs(parked) do notes[#notes + 1] = name .. ": offline (too much latency to play along)" end
  return notes, #plan + #mute + #parked
end

-- A toggle script: registers itself, runs, and shows on its button whether it's on.
function M.toggle(title, mode, turn_on)
  local _, script, section, command = R.get_action_context()
  R.AddRemoveReaScript(true, 0, script, true)
  M.install(script:match("^(.*)[/\\]"))
  local was = M.is_on(mode)
  R.Undo_BeginBlock()
  R.PreventUIRefresh(1)
  local ok, notes, count = pcall(function()
    M.off(mode)
    if not was then return turn_on() end
    return { "Off. Everything it did is removed." }, 1
  end)
  if not ok then M.off(mode) end
  R.PreventUIRefresh(-1)
  R.TrackList_AdjustWindows(false)
  R.UpdateArrange()
  R.Undo_EndBlock(title .. (was and " off" or " on"), -1)
  if command and command > 0 then
    R.SetToggleCommandState(section, command, ok and not was and 1 or 0)
    R.RefreshToolbar2(section, command)
  end
  local said = ok and notes or { "Failed, and put everything back: " .. tostring(notes) }
  if ok and count == 0 then said = { "Nothing to do: no tracks it knows in this tab." } end
  R.ClearConsole()
  R.ShowConsoleMsg(title .. (ok and not was and " ON\n  " or "\n  ") .. table.concat(said, "\n  ") .. "\n")
end

return M
