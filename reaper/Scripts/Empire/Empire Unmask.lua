-- Empire Unmask
-- A switch that clears space in a busy sketch or master, with no bounce. The bass dips
-- under the kick; one drum kit is primary and the others dip while it plays, and are
-- whole when it doesn't; synths lose the low end under their lowest note and a little
-- midrange. Run it again to take it all off.
--
-- To choose the primary kit, select one of its tracks before turning this on. The
-- choice is remembered for the project. Otherwise it's the kit with a kick and a snare.

local R = reaper
local HERE = ({ R.get_action_context() })[2]:match("^(.*)[/\\]")
package.path = HERE .. "/empire_panel/?.lua;" .. package.path
local unmask = require("unmask")

unmask.toggle("Empire Unmask", unmask.UNMASK, function()
  local chosen
  for i, t in ipairs(unmask.read_tracks()) do
    local picked = R.IsTrackSelected(t.track) and t.role == "drums"
    local _, remembered = R.GetProjExtState(0, "empire", "primary_kit")
    if picked then chosen = t.track break end
    if remembered == R.GetTrackGUID(t.track) then chosen = t.track end
  end
  if chosen then R.SetProjExtState(0, "empire", "primary_kit", R.GetTrackGUID(chosen)) end
  return unmask.unmask_on(chosen)
end)
