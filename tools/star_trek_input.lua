-- Map the cabinet keys onto a Genesis pad for the Star Trek port.
-- Fire/A = Left Ctrl, B = 1, C = 2, Start = Left Alt.
-- 1/2 are sent on pad 2 because the port treats pad-1 B as Fire.
-- Default MAME Genesis keys such as S, 1, and 2 are cleared first so they
-- cannot leak through as B or Start.

local P1 = ":ctrl1:mdpad:PAD"
local P2 = ":ctrl2:mdpad:PAD"
local remapped = false

local function input_seq(token)
    return manager.machine.input:seq_from_tokens(token)
end

local function set_seq(port_tag, name, token)
    local port = manager.machine.ioport.ports[port_tag]
    if port ~= nil and port.fields[name] ~= nil then
        port.fields[name]:set_input_seq("standard", input_seq(token))
    end
end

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

local function remap_inputs()
    -- Drop every default Genesis key, including S = P2 B, 1 = P1 Start, 2 = P2 Start.
    for _, name in ipairs({
        "P1 Up", "P1 Down", "P1 Left", "P1 Right",
        "P1 A", "P1 B", "P1 C", "P1 Start",
    }) do
        set_seq(P1, name, "NONE")
    end
    for _, name in ipairs({
        "P2 Up", "P2 Down", "P2 Left", "P2 Right",
        "P2 A", "P2 B", "P2 C", "P2 Start",
    }) do
        set_seq(P2, name, "NONE")
    end

    set_seq(P1, "P1 Up", "KEYCODE_UP")
    set_seq(P1, "P1 Down", "KEYCODE_DOWN")
    set_seq(P1, "P1 Left", "KEYCODE_LEFT")
    set_seq(P1, "P1 Right", "KEYCODE_RIGHT")
    set_seq(P1, "P1 A", "KEYCODE_LCONTROL")
    set_seq(P1, "P1 Start", "KEYCODE_LALT OR KEYCODE_RALT")
    set_seq(P2, "P2 B", "KEYCODE_1")
    set_seq(P2, "P2 C", "KEYCODE_2")
    remapped = true
end

pcall(remap_inputs)

emu.register_frame_done(function()
    if not remapped then
        remap_inputs()
    end

    set_field(P1, "P1 Up", pressed("KEYCODE_UP"))
    set_field(P1, "P1 Down", pressed("KEYCODE_DOWN"))
    set_field(P1, "P1 Left", pressed("KEYCODE_LEFT"))
    set_field(P1, "P1 Right", pressed("KEYCODE_RIGHT"))
    set_field(P1, "P1 A", pressed("KEYCODE_LCONTROL"))
    set_field(P1, "P1 Start", pressed("KEYCODE_LALT") or pressed("KEYCODE_RALT"))
    set_field(P1, "P1 B", false)
    set_field(P1, "P1 C", false)

    set_field(P2, "P2 Up", false)
    set_field(P2, "P2 Down", false)
    set_field(P2, "P2 Left", false)
    set_field(P2, "P2 Right", false)
    set_field(P2, "P2 A", false)
    set_field(P2, "P2 B", pressed("KEYCODE_1"))
    set_field(P2, "P2 C", pressed("KEYCODE_2"))
    set_field(P2, "P2 Start", false)
end)
