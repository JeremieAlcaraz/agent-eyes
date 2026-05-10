-- Fixture level 1: runtime error intentionally triggered by config autocmd.
-- Open this file with kickstart-puppet to reproduce.

local M = {}

function M.ok()
  return "this file itself is valid, bug comes from missing module in config"
end

return M
