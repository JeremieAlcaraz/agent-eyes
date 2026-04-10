local M = {}

local state = {
  buf = nil,
  win = nil,
}

local function ensure_overlay()
  if state.buf == nil or not vim.api.nvim_buf_is_valid(state.buf) then
    state.buf = vim.api.nvim_create_buf(false, true)
    vim.api.nvim_buf_set_lines(state.buf, 0, -1, false, {
      "BUG: Overlay should NOT cover completion menu",
      "Expected: popup menu visible",
      "Actual: this float hijacks focus area",
    })
  end

  if state.win == nil or not vim.api.nvim_win_is_valid(state.win) then
    state.win = vim.api.nvim_open_win(state.buf, false, {
      relative = "editor",
      row = 1,
      col = 8,
      width = 52,
      height = 3,
      style = "minimal",
      border = "rounded",
      zindex = 220,
    })
  end
end

function M.setup()
  vim.api.nvim_create_autocmd("InsertEnter", {
    pattern = "*training/fixtures/level2/*",
    callback = function()
      ensure_overlay()
    end,
    desc = "Intentional overlay bug for completion UI",
  })

  vim.api.nvim_create_autocmd("CompleteChanged", {
    callback = function()
      if vim.fn.pumvisible() == 1 and state.win and vim.api.nvim_win_is_valid(state.win) then
        local p = vim.fn.pum_getpos()
        vim.api.nvim_win_set_config(state.win, {
          relative = "editor",
          row = math.max(p.row - 1, 1),
          col = math.max(p.col - 1, 1),
          width = 52,
          height = 3,
          style = "minimal",
          border = "rounded",
          zindex = 220,
        })
      end
    end,
    desc = "Intentional wrong placement: overlay follows completion popup",
  })

  vim.api.nvim_create_user_command("PuppetOverlayClose", function()
    if state.win and vim.api.nvim_win_is_valid(state.win) then
      vim.api.nvim_win_close(state.win, true)
    end
  end, {})
end

return M
