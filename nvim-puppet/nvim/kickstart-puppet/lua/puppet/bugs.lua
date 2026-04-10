local M = {}

function M.setup(level)
  if level >= 1 then
    require("puppet.bug.level1_runtime_error").setup()
  end

  if level >= 2 then
    require("puppet.bug.level2_overlay_completion").setup()
  end

  if level >= 3 then
    require("puppet.bug.level3_statusline_drift").setup()
  end
end

return M
