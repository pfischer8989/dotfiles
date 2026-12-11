-- lua5.4 empire_panel/test_kit.lua (from reaper/Scripts/Empire)
package.path = "empire_panel/?.lua;" .. package.path
reaper = {}
local K = require("kit")
local L = require("latency")
local failed = 0
local function check(name, got, want)
  if got ~= want then failed = failed + 1 print("FAIL " .. name .. ": got " .. tostring(got) .. ", want " .. tostring(want)) end
end
check("left pin", K.pair_name("Kick L"), "Kick")
check("dotted", K.pair_name("Snare.R"), "Snare")
check("kontakt's own", K.pair_name("st.3 L"), nil)
check("plain out", K.pair_name("Out 5"), nil)
check("empty", K.pair_name(nil), nil)
local n = K.names(3, { [2] = "Kick L", [4] = "st.3 L", [6] = "OH L" }, nil, "Out")
check("from pins", n[1], "Kick")
check("generic falls back", n[2], "Out 3")
check("third", n[3], "OH")
check("given names win", K.names(2, { [2] = "Kick L" }, { "Low Boom", "Snare" }, "Out")[1], "Low Boom")
check("same name twice", K.names(2, nil, { "Tom", "Tom" }, "Out")[2], "Tom 3")
check("LANDR is slow", L.is_slow("VST3: LANDR Mastering Pro (LANDR)"), true)
check("Curves Resolve is slow", L.is_slow("VST3: Curves Resolve Stereo (Waves)"), true)
check("Punish isn't", L.is_slow("VST3: Punish (Heavyocity)"), false)
if failed > 0 then os.exit(1) end
print("ok")
