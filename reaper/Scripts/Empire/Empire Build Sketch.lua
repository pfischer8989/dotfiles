-- Empire Build Sketch
-- Builds an idea board from a sketch file: one short loop per song section, in
-- its own region, and a track per part with a fixed lane per option. Loop a
-- section and click clips to launch them (Empire Sketch Launcher), then run
-- Empire Build Master. Reads the file named by ~/.empire/reaper/sketches/latest.
-- A section can set its own tempo, time signature and clip length; the board
-- gets a tempo marker wherever they change.

local R = reaper
local HERE = ({ R.get_action_context() })[2]:match("^(.*)[/\\]")
package.path = HERE .. "/empire_panel/?.lua;" .. package.path
local core = require("core")
local project = require("project")
local latency = require("latency")

local SKETCHES = os.getenv("HOME") .. "/.empire/reaper/sketches"
local COLORS = { R.ColorToNative(92, 140, 214), R.ColorToNative(224, 160, 70), R.ColorToNative(120, 190, 120),
                 R.ColorToNative(190, 110, 190) }

local function fail(text)
  R.ShowConsoleMsg("Empire Build Sketch: " .. text .. "\n")
end

local function read_file(path)
  local f = io.open(path, "r")
  if not f then return nil end
  local text = f:read("a")
  f:close()
  return text
end

local function write_log(text)
  local f = io.open(SKETCHES .. "/sketch.log", "a")
  if f then
    f:write(os.date("%Y-%m-%d %H:%M:%S "), text, "\n")
    f:close()
  end
end

local function insert_clip(track, clip, start_qn, length_qn, ppq, lane, template)
  local item = R.CreateNewMIDIItemInProj(track, start_qn, start_qn + length_qn, true)
  R.SetMediaItemInfo_Value(item, "I_FIXEDLANE", lane)
  R.SetMediaItemInfo_Value(item, "B_LOOPSRC", 1)
  R.SetMediaItemInfo_Value(item, "I_CUSTOMCOLOR", COLORS[lane % #COLORS + 1] | 0x1000000)
  R.SetMediaItemInfo_Value(item, "B_MUTE", lane == 0 and 0 or 1)
  local take = R.GetActiveTake(item)
  for _, n in ipairs(clip.notes) do
    local on = R.MIDI_GetPPQPosFromProjQN(take, start_qn + n[1] / ppq)
    local off = R.MIDI_GetPPQPosFromProjQN(take, start_qn + (n[1] + n[4]) / ppq)
    R.MIDI_InsertNote(take, false, false, on, off, n[3], core.drum_note(template, n[2]), n[5], true)
  end
  R.MIDI_Sort(take)
  local name = string.format("%s %s %s%s", clip.section, clip.part, clip.option,
    clip.label and (": " .. clip.label) or "")
  R.GetSetMediaItemTakeInfo_String(take, "P_NAME", name, true)
  R.GetSetMediaItemTakeInfo_String(take, "P_EXT:empire_ids", clip.section .. "/" .. clip.part .. "/" .. clip.option, true)
end

-- Registers the scripts a sketch uses and starts the launcher if it's stopped.
local function register_scripts()
  for _, name in ipairs({ "Empire Build Master", "Empire Sketch Next Section", "Empire Sketch Previous Section",
                          "Empire Unmask", "Empire Tracking Mode", "Empire Split Outputs" }) do
    R.AddRemoveReaScript(true, 0, HERE .. "/" .. name .. ".lua", true)
  end
  local launcher = R.AddRemoveReaScript(true, 0, HERE .. "/Empire Sketch Launcher.lua", true)
  if R.GetToggleCommandState(launcher) ~= 1 then R.Main_OnCommand(launcher, 0) end
end

local function build(path, doc)
  local started = R.time_precise()
  local setup = doc.setup
  local template = R.GetResourcePath() .. "/ProjectTemplates/Empire Song.RPP"
  if not R.file_exists(template) then return fail("run Empire Build Templates first") end
  for _, part in ipairs(doc.parts) do
    if part.template and not project.template_file(part.template) then
      return fail("no track template called " .. part.template)
    end
  end

  if not project.is_empty() then R.Main_OnCommand(40859, 0) end -- new project tab
  R.Main_openProject("template:noprompt:" .. template)
  local starts = core.sketch_starts(doc)
  project.set_tempo_map(setup, starts)
  latency.park(false) -- LANDR and Curves wait for the mix: their latency gets in the way
  local loaded = R.time_precise()

  local tracks, templates = {}, {}
  for _, part in ipairs(doc.parts) do
    local track
    if part.template then
      track = project.insert_template(HERE, part.template)
    else
      R.InsertTrackAtIndex(R.CountTracks(0), true)
      track = R.GetTrack(0, R.CountTracks(0) - 1)
    end
    R.GetSetMediaTrackInfo_String(track, "P_NAME", part.name, true)
    R.SetMediaTrackInfo_Value(track, "I_FREEMODE", 2)
    R.SetMediaTrackInfo_Value(track, "I_NUMFIXEDLANES", doc.options)
    tracks[part.name] = track
    templates[part.name] = part.template
    project.set_drum_kit(track, part.template)
    local fx = R.TrackFX_GetInstrument(track)
    local _, instrument = R.TrackFX_GetFXName(track, fx, "")
    write_log(string.format("%s on %s", part.name, fx >= 0 and instrument or "no instrument"))
  end
  local plugins = R.time_precise()

  R.Undo_BeginBlock()
  R.PreventUIRefresh(1)
  local section_index = {}
  for i, section in ipairs(setup.sections) do
    section_index[section.name] = i
    local first, last = starts[i], starts[i] + core.loop_bars(doc, section)
    R.AddProjectMarker2(0, true, R.TimeMap2_beatsToTime(0, 0, first), R.TimeMap2_beatsToTime(0, 0, last), section.name, -1, 0)
  end
  for _, clip in ipairs(doc.clips) do
    local i = section_index[clip.section]
    local section = setup.sections[i]
    local _, num, den = core.section_meter(setup, section)
    local start_qn = R.TimeMap2_timeToQN(0, R.TimeMap2_beatsToTime(0, 0, starts[i]))
    insert_clip(tracks[clip.part], clip, start_qn, core.loop_bars(doc, section) * core.bar_qn(num, den), doc.ppq,
      core.option_lane(clip.option, doc.options), templates[clip.part])
  end
  for _, track in pairs(tracks) do
    for lane = 0, doc.options - 1 do
      R.GetSetMediaTrackInfo_String(track, "P_LANENAME:" .. lane, string.char(65 + lane), true)
      R.SetMediaTrackInfo_Value(track, "C_LANEPLAYS:" .. lane, 2) -- every lane plays; item mutes do the choosing
    end
  end
  R.SelectAllMediaItems(0, false)
  R.PreventUIRefresh(-1)
  R.Undo_EndBlock("Empire: build sketch", -1)

  local root_ok, scale_ok = project.set_key(setup.key, setup.scale)
  R.SetProjExtState(0, "empire", "sketch", path)
  R.SetProjExtState(0, "empire", "role", "sketch")
  R.SetProjExtState(0, "empire", "loop_bars", tostring(doc.loop_bars))
  R.SetProjExtState(0, "empire", "sections", tostring(#setup.sections))
  R.SetProjExtState(0, "empire", "section_starts", table.concat(starts, ","))
  local regions = project.regions()
  project.loop_region(regions[1])
  R.GetSet_ArrangeView2(0, true, 0, 0, 0, regions[#regions].stop)
  R.TrackList_AdjustWindows(false)
  R.UpdateArrange()
  register_scripts()
  local now = R.time_precise()
  write_log(string.format("built %s: %d clips, %d parts, midi root %s, scale %s; template %.1fs, plugins %.1fs, clips %.1fs",
    path, #doc.clips, #doc.parts, root_ok and "set" or "not set", scale_ok and "set" or "not set", loaded - started, plugins - loaded, now - plugins))
end

local path = R.GetExtState("Empire", "sketch")
if path ~= "" then
  R.DeleteExtState("Empire", "sketch", false)
else
  path = (read_file(SKETCHES .. "/latest") or ""):gsub("%s+$", "")
end
local text = read_file(path)
if not text then
  fail("can't read a sketch at '" .. path .. "'")
else
  local ok, decoded = pcall(core.json_decode, text)
  local doc, err = nil, tostring(decoded)
  if ok then doc, err = core.check_sketch(decoded) end
  if doc then build(path, doc) else fail(path .. ": " .. tostring(err)) end
end
