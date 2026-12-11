-- Plugins with so much latency that playing along with them is no good: LANDR
-- Mastering Pro and Waves' Curves. They stay in the chains, offline, until the song
-- is mixed or mastered. Offline rather than bypassed, because a bypassed plugin may
-- still be delay-compensated; offline keeps its settings and adds nothing.

local M = {}

M.NAMES = { "LANDR Mastering", "Curves Resolve", "Curves AQ" }

function M.is_slow(fx_name)
  for _, n in ipairs(M.NAMES) do
    if (fx_name or ""):find(n, 1, true) then return true end
  end
  return false
end

local R = reaper

local function each_fx(f)
  local master = R.GetMasterTrack(0)
  for i = -1, R.CountTracks(0) - 1 do
    local track = i < 0 and master or R.GetTrack(0, i)
    for fx = 0, R.TrackFX_GetCount(track) - 1 do
      local _, name = R.TrackFX_GetFXName(track, fx, "")
      if M.is_slow(name) then f(track, fx, name) end
    end
  end
end

-- Takes the slow plugins of the open project offline. With remember, it notes which
-- it took, so restore() brings back only those. Returns the names.
function M.park(remember)
  local taken = {}
  each_fx(function(track, fx, name)
    if not R.TrackFX_GetOffline(track, fx) then
      R.TrackFX_SetOffline(track, fx, true)
      taken[#taken + 1] = name:gsub("^%w+i?: ", "")
      if remember then
        local _, had = R.GetSetMediaTrackInfo_String(track, "P_EXT:empire_offline", "", false)
        R.GetSetMediaTrackInfo_String(track, "P_EXT:empire_offline", had .. R.TrackFX_GetFXGUID(track, fx) .. ",", true)
      end
    end
  end)
  return taken
end

function M.restore()
  local master = R.GetMasterTrack(0)
  for i = -1, R.CountTracks(0) - 1 do
    local track = i < 0 and master or R.GetTrack(0, i)
    local _, had = R.GetSetMediaTrackInfo_String(track, "P_EXT:empire_offline", "", false)
    if had ~= "" then
      for fx = 0, R.TrackFX_GetCount(track) - 1 do
        if had:find(R.TrackFX_GetFXGUID(track, fx), 1, true) then R.TrackFX_SetOffline(track, fx, false) end
      end
      R.GetSetMediaTrackInfo_String(track, "P_EXT:empire_offline", "", true)
    end
  end
end

return M
