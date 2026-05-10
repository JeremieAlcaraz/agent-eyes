-- Fixture level 3: statusline drift/flicker in insert mode.
-- Repro:
--   1) :e training/fixtures/level3/statusline_drift.lua
--   2) Enter insert mode and type continuously.
--   3) Observe statusline/showmode instability.
--   4) Run :PuppetStatusFix to stop injected bug.

local text = {
  "This fixture helps test UI instability diagnostics.",
  "Type here in insert mode to reproduce flicker.",
  "Then capture textual snapshot for analysis.",
}

return table.concat(text, "\n")
