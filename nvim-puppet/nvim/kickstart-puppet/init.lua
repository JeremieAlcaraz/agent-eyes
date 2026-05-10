vim.g.mapleader = " "

vim.o.number = true
vim.o.relativenumber = false
vim.o.termguicolors = true
vim.o.signcolumn = "yes"
vim.o.updatetime = 200
vim.o.completeopt = "menu,menuone,noselect"
vim.o.cmdheight = 1

local level = tonumber(vim.env.PUPPET_BUG_LEVEL or "1") or 1

require("puppet.bugs").setup(level)

vim.api.nvim_create_user_command("PuppetBugInfo", function()
  vim.notify(string.format("kickstart-puppet loaded (PUPPET_BUG_LEVEL=%d)", level), vim.log.levels.INFO)
end, {})

vim.api.nvim_create_autocmd("VimEnter", {
  callback = function()
    vim.schedule(function()
      vim.notify("kickstart-puppet ready. Open training/fixtures/* to reproduce UI bugs.", vim.log.levels.WARN)
    end)
  end,
})
