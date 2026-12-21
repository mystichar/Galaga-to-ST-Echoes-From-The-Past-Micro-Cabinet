-- Map the Galaga cabinet keys onto a Genesis pad for the Star Trek port.
-- Fire is A, 1 Player is B, 2 Players is C, Credit is Start.
-- 1/2 are sent on pad 2 because the current port treats pad-1 B as Fire.

local function pressed(token)
    local input = manager.machine.input
    return input:seq_pressed(input:seq_from_tokens(token))
end

local function set_field(port_tag, name, on)
    local port = manager.machine.ioport.ports[port_tag]
    if port ~= nil and port.fields[name] ~= nil then
        port.fields[name]:set_value(on and 1 or 0)
    end
end

emu.register_frame_done(function()
    local p1 = ":ctrl1:mdpad:PAD"
    local p2 = ":ctrl2:mdpad:PAD"

    set_field(p1, "P1 Up", pressed("KEYCODE_UP"))
    set_field(p1, "P1 Down", pressed("KEYCODE_DOWN"))
    set_field(p1, "P1 Left", pressed("KEYCODE_LEFT"))
    set_field(p1, "P1 Right", pressed("KEYCODE_RIGHT"))
    set_field(p1, "P1 A", pressed("KEYCODE_LCONTROL"))
    set_field(p1, "P1 Start", pressed("KEYCODE_LALT") or pressed("KEYCODE_RALT"))

    -- Keep unused pad-1 face buttons released so a default MAME binding
    -- cannot turn 1 Player into Fire/A.
    set_field(p1, "P1 B", false)
    set_field(p1, "P1 C", false)

    set_field(p2, "P2 Up", false)
    set_field(p2, "P2 Down", false)
    set_field(p2, "P2 Left", false)
    set_field(p2, "P2 Right", false)
    set_field(p2, "P2 A", false)
    set_field(p2, "P2 B", pressed("KEYCODE_1"))
    set_field(p2, "P2 C", pressed("KEYCODE_2"))
    set_field(p2, "P2 Start", false)
end)
