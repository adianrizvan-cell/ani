local path = os.getenv("ANI_BOOKMARK")
if not path then return end
local ready = false
local function save()
    if not ready then return end
    local t = mp.get_property_number("time-pos")
    if not t or t < 0 then return end
    local f = io.open(path .. ".tmp", "w")
    if f then
        f:write(string.format("%.6f", t))
        f:close()
        if not os.rename(path .. ".tmp", path) then
            os.remove(path)
            os.rename(path .. ".tmp", path)
        end
    end
end
mp.register_event("playback-restart", function() ready = true; save() end)
mp.add_periodic_timer(2, save)
mp.add_hook("on_unload", 50, save)
mp.register_event("end-file", function(e)
    ready = false
    if e.reason == "eof" then
        os.remove(path)
        local helper = os.getenv("ANI_NEXT_HELPER")
        if helper then mp.commandv("run", os.getenv("ANI_PYTHON"), helper, "--autoplay") end
    end
end)
