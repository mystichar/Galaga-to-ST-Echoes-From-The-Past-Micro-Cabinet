-- MAME 0.289 mygalag. Load at time zero. No writes to emulated memory.
local cpu = manager.machine.devices[":maincpu"]
local mem = cpu.spaces["program"]
local pad = manager.machine.ioport.ports[":PAD1"].fields
local frame, taps = 0, {}
local function log(kind, data)
    print(string.format("%06d %06X %-7s %s",frame,cpu.state["PC"].value,kind,data))
end
local function watch(lo,hi,label)
    taps[#taps+1] = mem:install_write_tap(lo,hi,label,function(addr,data,mask)
        log(label,string.format("%06X %04X mask=%04X",addr,data,mask))
    end)
end
watch(0xb01000,0xb010ff,"sys")
watch(0xb00000,0xb000ff,"ext")
watch(0xa11310,0xa11311,"assist")
watch(0x000000,0x000001,"latch")
watch(0xff1646,0xff1647,"ram")
local keys={"1 Player Start","Coin Button 1","Coin Button 2"}
emu.register_frame_done(function()
    frame=frame+1
    for i,key in ipairs(keys) do
        if frame%360==i*100 then
            pad[key]:set_value(1)
            log("press",key)
        elseif frame%360==i*100+15 then
            pad[key]:clear_value()
            log("release",key)
        end
    end
    if frame%60==0 or frame==10 then
        log("sample",string.format("SSP=%08X reset=%08X RAM_FF1646=%02X taps=%d",
            mem:read_u32(0),mem:read_u32(4),mem:read_u8(0xff1646),#taps))
    end
    if frame%120==0 then manager.machine.video:snapshot() end
end)
