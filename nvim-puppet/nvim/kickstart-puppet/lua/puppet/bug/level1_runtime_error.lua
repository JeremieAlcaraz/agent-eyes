local M = {}

function M.setup()
  vim.api.nvim_create_autocmd("BufEnter", {
    pattern = "*training/fixtures/level1/*",
    callback = function()
      vim.schedule(function()
        local broken = require("puppet.bug.missing_runtime_module")
        broken.start()
      end)
    end,
    desc = "Intentional runtime error for debug training",
  })
end

return M
