-- Empire Split Outputs
-- Select instrument tracks (a Kontakt with Oblivion Drums, Atlas, Superior Drummer...)
-- and run this: each becomes a folder with the instrument and one track per stereo
-- output, named from the plugin's outputs, so every drum or mic gets its own fader.
-- What plays on which output is set in the plugin: in Oblivion Drums' and Analog
-- Hybrid Drums' Kit Designer, the routing button on each pad; Kontakt needs the
-- outputs made first (Outputs panel, +, 16 stereo).

local R = reaper
local HERE = ({ R.get_action_context() })[2]:match("^(.*)[/\\]")
package.path = HERE .. "/empire_panel/?.lua;" .. package.path
local kit = require("kit")

local picked = {}
for i = 0, R.CountSelectedTracks(0) - 1 do picked[#picked + 1] = R.GetSelectedTrack(0, i) end
local said = {}
R.Undo_BeginBlock()
R.PreventUIRefresh(1)
for _, track in ipairs(picked) do
  local _, name = R.GetSetMediaTrackInfo_String(track, "P_NAME", "", false)
  local folder, children = kit.split(track, {
    add_fx = function(child) R.TrackFX_AddByName(child, "VST3:TB Equalizer Pro (ToneBoosters)", false, -1) end })
  said[#said + 1] = folder and string.format("%s: %d output tracks", name, #children) or (name .. ": left alone, " .. children)
end
R.PreventUIRefresh(-1)
R.TrackList_AdjustWindows(false)
R.UpdateArrange()
R.Undo_EndBlock("Empire: split outputs", -1)
R.ShowConsoleMsg("Empire Split Outputs\n  " .. (#said > 0 and table.concat(said, "\n  ") or "Select an instrument track first.") .. "\n")
