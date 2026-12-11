-- Multi-output instruments: one track per stereo output, in a folder with the
-- instrument, so each drum or mic gets its own fader. The plugin decides what plays
-- on which output (a Kontakt pad's routing button, Atlas's pad output, Superior's
-- mixer); this makes the tracks that receive them.

local M = {}

M.MOST_OUTPUTS = 16 -- tracks besides the main pair: a 16-pad kit, each on its own

local GENERIC = { "^st%.?%s*%d+$", "^out%s*%d+$", "^output%s*%d+$", "^%d+$", "^main", "^aux", "^ch%.?%s*%d+$", "^$" }

-- "Kick L" -> "Kick"; a plain "st.3"/"Out 5" says nothing, so it gives nil.
function M.pair_name(pin)
  local name = (pin or ""):gsub("[%s%.%-_]*[LlRr]$", ""):gsub("[%s%.%-_]*[Ll]eft$", ""):gsub("^%s+", ""):gsub("%s+$", "")
  for _, pattern in ipairs(GENERIC) do
    if name:lower():find(pattern) then return nil end
  end
  return name
end

-- The names of the tracks for pairs 2..count+1: from the list given, else the plugin's
-- own pin names, else "<prefix> n". pins[k] is the name of output pin k (from 0).
function M.names(count, pins, given, prefix)
  local out, seen = {}, {}
  for k = 1, count do
    local name = given and given[k] or M.pair_name(pins and pins[k * 2]) or (prefix .. " " .. (k + 1))
    if seen[name] then name = name .. " " .. (k + 1) end
    seen[name] = true
    out[k] = name
  end
  return out
end

-- Names from a <chain>.outputs file: one a line, pair 2 first. Nil when there's none.
function M.read_names(path)
  local f = io.open(path, "r")
  if not f then return nil end
  local out = {}
  for raw in f:lines() do
    local line = raw:gsub("^%s+", ""):gsub("%s+$", "")
    if line ~= "" and not line:match("^#") then out[#out + 1] = line end
  end
  f:close()
  return #out > 0 and out or nil
end

-- ---------------------------------------------------------------- in REAPER

local R = reaper

local function pins_of(track, fx)
  local _, _, outs = R.TrackFX_GetIOSize(track, fx)
  local pins = {}
  for p = 0, (outs or 0) - 1 do
    local _, name = R.TrackFX_GetNamedConfigParm(track, fx, "out_pin_" .. p)
    pins[p] = name
  end
  return pins, outs or 0
end

-- Turns an instrument track into a kit: a folder named like it, holding it and a
-- track per output pair after the main one. o = { names = list, pairs = n, add_fx =
-- function(child), ext = folder's P_EXT:empire }. Returns the folder and the children.
function M.split(track, o)
  o = o or {}
  local fx = R.TrackFX_GetInstrument(track)
  if fx < 0 then return nil, "it has no instrument" end
  if R.GetMediaTrackInfo_Value(track, "I_FOLDERDEPTH") == 1 then return nil, "it's a folder already" end
  local pins, outs = pins_of(track, fx)
  local count = math.min(o.pairs or (o.names and #o.names) or (outs // 2 - 1), M.MOST_OUTPUTS, outs // 2 - 1)
  if count < 1 then return nil, "its plugin has one stereo output" end
  local _, name = R.GetSetMediaTrackInfo_String(track, "P_NAME", "", false)
  local names = M.names(count, pins, o.names, "Out")
  local color = R.GetMediaTrackInfo_Value(track, "I_CUSTOMCOLOR")
  local depth = R.GetMediaTrackInfo_Value(track, "I_FOLDERDEPTH")
  local at = math.floor(R.GetMediaTrackInfo_Value(track, "IP_TRACKNUMBER")) - 1

  R.InsertTrackAtIndex(at, true)
  local folder = R.GetTrack(0, at)
  R.GetSetMediaTrackInfo_String(folder, "P_NAME", name, true)
  R.SetMediaTrackInfo_Value(folder, "I_CUSTOMCOLOR", color)
  R.SetMediaTrackInfo_Value(folder, "I_FOLDERDEPTH", 1)
  if o.ext then R.GetSetMediaTrackInfo_String(folder, "P_EXT:empire", o.ext, true) end
  R.GetSetMediaTrackInfo_String(track, "P_NAME", name .. " (main 1/2)", true)
  R.SetMediaTrackInfo_Value(track, "I_FOLDERDEPTH", 0)
  R.SetMediaTrackInfo_Value(track, "I_NCHAN", math.max(R.GetMediaTrackInfo_Value(track, "I_NCHAN"), (count + 1) * 2))
  R.SetMediaTrackInfo_Value(track, "C_MAINSEND_NCH", 2) -- only 1/2 to the folder
  local children = {}
  for k = 1, count do
    local index = at + 1 + k
    R.InsertTrackAtIndex(index, false)
    local child = R.GetTrack(0, index)
    local pair = k + 1
    R.GetSetMediaTrackInfo_String(child, "P_NAME", string.format("%s %d/%d", names[k], pair * 2 - 1, pair * 2), true)
    R.SetMediaTrackInfo_Value(child, "I_CUSTOMCOLOR", color)
    local s = R.CreateTrackSend(track, child)
    R.SetTrackSendInfo_Value(track, 0, s, "I_SRCCHAN", (pair - 1) * 2)
    R.SetTrackSendInfo_Value(track, 0, s, "I_DSTCHAN", 0)
    R.SetTrackSendInfo_Value(track, 0, s, "I_SENDMODE", 3) -- after the plugin, before the fader
    R.SetTrackSendInfo_Value(track, 0, s, "I_MIDIFLAGS", 31) -- audio only
    if o.add_fx then o.add_fx(child) end
    children[k] = child
  end
  R.SetMediaTrackInfo_Value(children[count], "I_FOLDERDEPTH", depth - 1)
  return folder, children
end

return M
