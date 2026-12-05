"""终端呈现：一张表、一条进度、一句人话。"""

import os
import sys

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
MINT = "\033[38;5;35m"
AMBER = "\033[38;5;172m"
RED = "\033[38;5;167m"
GREY = "\033[38;5;245m"


class Out:
    def __init__(self, color=None, quiet=False):
        if color is None:
            color = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
        self.color = color
        self.quiet = quiet

    def paint(self, text, code):
        return f"{code}{text}{RESET}" if self.color else str(text)

    def info(self, text):
        if not self.quiet:
            print(text)

    def warn(self, text):
        print(self.paint("提示：", AMBER) + text if self.color else f"提示：{text}")

    def error(self, text):
        print(self.paint("错误：", RED) + text if self.color else f"错误：{text}", file=sys.stderr)

    def ok(self, text):
        print(self.paint("✓ ", MINT) + text if self.color else f"✓ {text}")

    def head(self, text):
        print(self.paint(text, BOLD))

     # ---------------------------------------------------------------- 表格
    def table(self, headers, rows, align=None):
        if not rows:
            return
        widths = [len(str(h)) for h in headers]
        for row in rows:
            for i, cell in enumerate(row):
                widths[i] = max(widths[i], len(str(cell)))
        align = align or ["<"] * len(headers)
        line = "  ".join(f"{str(h):{align[i]}{widths[i]}}" for i, h in enumerate(headers))
        print(self.paint(line, GREY))
        for row in rows:
            print("  ".join(f"{str(c):{align[i]}{widths[i]}}" for i, c in enumerate(row)))
