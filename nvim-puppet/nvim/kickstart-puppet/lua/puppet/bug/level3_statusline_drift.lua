local M = {}

local timer
local tick = 0
local original = {
  showmode = vim.o.showmode,
  laststatus = vim.o.laststatus,
  statusline = vim.o.statusline,
}

local function apply_drift_visuals()
  tick = tick + 1
  local phase = (tick % 2 == 0)

  vim.o.showmode = not phase
  vim.o.laststatus = phase and 2 or 3

  if phase then
    vim.o.statusline = "%#ErrorMsg# [DRIFT BUG] STATUSLINE DESYNC ⚠ %#Normal# %f %= %l:%c"
  else
    vim.o.statusline = "%#WarningMsg# [drift] focus? mode? %#Normal# %f %= %p%%"
  end
end

local function stop_and_restore()
  if timer then
    timer:stop()
    timer:close()
    timer = nil
  end

  vim.o.showmode = original.showmode
  vim.o.laststatus = original.laststatus
  vim.o.statusline = original.statusline
end

function M.setup()
  timer = vim.loop.new_timer()

  timer:start(
    400,
    700,
    vim.schedule_wrap(function()
      if vim.fn.mode() == "i" then
        apply_drift_visuals()
      end
    end)
  )

  vim.api.nvim_create_autocmd("VimLeavePre", {
    callback = function()
      stop_and_restore()
    end,
  })

  vim.api.nvim_create_user_command("PuppetStatusFix", function()
    stop_and_restore()
    vim.notify("Statusline drift bug stopped", vim.log.levels.INFO)
  end, {})
end

return M
