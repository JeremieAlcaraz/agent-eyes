#!/usr/bin/env python3
import argparse
from pathlib import Path
import pynvim


def build_snapshot(nvim):
    return nvim.exec_lua(
        """
local lines = {}
local max_lines = vim.o.lines
local max_cols = vim.o.columns
for i = 1, max_lines do
  local row = {}
  for j = 1, max_cols do
    row[#row + 1] = vim.fn.screenstring(i, j)
  end
  lines[#lines + 1] = table.concat(row)
end
return table.concat(lines, "\\n")
"""
    )


def main():
    parser = argparse.ArgumentParser(description="Capture textual Neovim screen snapshot over RPC")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=6670)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    nvim = pynvim.attach("tcp", address=args.host, port=args.port)
    snapshot = build_snapshot(nvim)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(snapshot + "\n", encoding="utf-8")
    print(f"snapshot saved: {out}")


if __name__ == "__main__":
    main()
