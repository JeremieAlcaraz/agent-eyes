-- Fixture level 2: open this file, type in Insert mode, trigger completion.
-- Repro idea:
--   1) :e training/fixtures/level2/completion_overlay.lua
--   2) Go to last line, type "vim.api.n"
--   3) Press <C-n> to force keyword completion menu
--   4) Observe overlay window covering completion popup.
--
-- Keywords to help completion:
-- vim.api.nvim_buf_get_lines
-- vim.api.nvim_buf_set_lines
-- vim.api.nvim_echo
-- vim.api.nvim_win_set_config

local api = vim.api

api.nvim_echo({ { "Completion overlay fixture loaded", "WarningMsg" } }, false, {})

local function hello_world()
  return "type vim.api.n to get popup and observe overlay"
end

return {
  hello_world = hello_world,
}
