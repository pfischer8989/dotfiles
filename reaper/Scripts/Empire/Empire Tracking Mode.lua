-- Empire Tracking Mode
-- A switch for recording guitar: turns the drums, bass and synths down, scoops the
-- synths' midrange and mutes the MIDI guitar guide, takes LANDR and Curves offline (their latency), so you can hear yourself play. Run
-- it again to put everything back. It only adds plugins ("Empire Tracking") and
-- deletes them again, so your faders and settings aren't touched. Mix bounces and
-- masters leave it out.

local HERE = ({ reaper.get_action_context() })[2]:match("^(.*)[/\\]")
package.path = HERE .. "/empire_panel/?.lua;" .. package.path
local unmask = require("unmask")
unmask.toggle("Empire Tracking Mode", unmask.TRACKING, unmask.tracking_on)
