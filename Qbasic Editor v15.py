import tkinter as tk
from tkinter import filedialog, messagebox
import os
import re
import math
import random
import time

try:
    import winsound
except Exception:
    winsound = None


# ==========================================================
# QBASIC palette (0..15)
# ==========================================================
QBASIC_COLORS = {
    0:"#000000", 1:"#0000AA", 2:"#00AA00", 3:"#00AAAA",
    4:"#AA0000", 5:"#AA00AA", 6:"#AA5500", 7:"#AAAAAA",
    8:"#555555", 9:"#5555FF", 10:"#55FF55", 11:"#55FFFF",
    12:"#FF5555", 13:"#FF55FF", 14:"#FFFF55", 15:"#FFFFFF"
}


# ==========================================================
# Framebuffer (PhotoImage + color-index buffer)
# ==========================================================
class FrameBuffer:
    def __init__(self, parent, width=640, height=400, bg_index=0):
        self.w = int(width)
        self.h = int(height)
        self.bg = int(bg_index) & 15

        self.canvas = tk.Canvas(
            parent,
            width=self.w,
            height=self.h,
            bg=QBASIC_COLORS[self.bg],
            highlightthickness=0,
            bd=0
        )
        self.canvas.pack(fill="none", expand=False)

        self.img = tk.PhotoImage(width=self.w, height=self.h)
        self.canvas.create_image(0, 0, image=self.img, anchor="nw")

        self.buf = [[self.bg for _ in range(self.w)] for _ in range(self.h)]
        self.clear(self.bg)

    def set_bg(self, bg_index: int):
        self.bg = int(bg_index) & 15
        self.canvas.configure(bg=QBASIC_COLORS[self.bg])

    def _clamp_xy(self, x, y):
        return max(0, min(self.w - 1, int(x))), max(0, min(self.h - 1, int(y)))

    def _update_region(self, x0, y0, x1, y1):
        x0, y0 = self._clamp_xy(x0, y0)
        x1, y1 = self._clamp_xy(x1, y1)
        if x1 < x0 or y1 < y0:
            return

        rows = []
        for y in range(y0, y1 + 1):
            row = "{" + " ".join(QBASIC_COLORS[self.buf[y][x]] for x in range(x0, x1 + 1)) + "}"
            rows.append(row)
        self.img.put(" ".join(rows), to=(x0, y0, x1 + 1, y1 + 1))

    def clear(self, bg_index=None):
        if bg_index is None:
            bg_index = self.bg
        bg_index = int(bg_index) & 15
        self.set_bg(bg_index)
        for y in range(self.h):
            row = self.buf[y]
            for x in range(self.w):
                row[x] = bg_index
        self._update_region(0, 0, self.w - 1, self.h - 1)

    def pset(self, x, y, c):
        x, y = self._clamp_xy(x, y)
        c = int(c) & 15
        self.buf[y][x] = c
        self._update_region(x, y, x, y)

    def point(self, x, y):
        x, y = self._clamp_xy(x, y)
        return self.buf[y][x]

    def line(self, x0, y0, x1, y1, c, box=False, fill=False):
        c = int(c) & 15
        x0, y0 = self._clamp_xy(x0, y0)
        x1, y1 = self._clamp_xy(x1, y1)

        if box:
            xa, xb = sorted([x0, x1])
            ya, yb = sorted([y0, y1])
            if fill:
                for y in range(ya, yb + 1):
                    row = self.buf[y]
                    for x in range(xa, xb + 1):
                        row[x] = c
                self._update_region(xa, ya, xb, yb)
            else:
                for x in range(xa, xb + 1):
                    self.buf[ya][x] = c
                    self.buf[yb][x] = c
                for y in range(ya, yb + 1):
                    self.buf[y][xa] = c
                    self.buf[y][xb] = c
                self._update_region(xa, ya, xb, yb)
            return

        # Bresenham
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy

        x, y = x0, y0
        xmin = xmax = x
        ymin = ymax = y

        while True:
            self.buf[y][x] = c
            xmin, xmax = min(xmin, x), max(xmax, x)
            ymin, ymax = min(ymin, y), max(ymax, y)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

        self._update_region(xmin, ymin, xmax, ymax)

    def circle(self, xc, yc, r, c, fill=False):
        c = int(c) & 15
        xc, yc = int(xc), int(yc)
        r = abs(int(r))

        x = r
        y = 0
        err = 0

        xmin = xmax = xc
        ymin = ymax = yc

        def plot(px, py):
            nonlocal xmin, xmax, ymin, ymax
            if 0 <= px < self.w and 0 <= py < self.h:
                self.buf[py][px] = c
                xmin, xmax = min(xmin, px), max(xmax, px)
                ymin, ymax = min(ymin, py), max(ymax, py)

        while x >= y:
            if fill:
                for px in range(xc - x, xc + x + 1):
                    plot(px, yc + y); plot(px, yc - y)
                for px in range(xc - y, xc + y + 1):
                    plot(px, yc + x); plot(px, yc - x)
            else:
                plot(xc + x, yc + y)
                plot(xc + y, yc + x)
                plot(xc - y, yc + x)
                plot(xc - x, yc + y)
                plot(xc - x, yc - y)
                plot(xc - y, yc - x)
                plot(xc + y, yc - x)
                plot(xc + x, yc - y)

            y += 1
            if err <= 0:
                err += 2 * y + 1
            if err > 0:
                x -= 1
                err -= 2 * x + 1

        self._update_region(xmin, ymin, xmax, ymax)

    def paint(self, x, y, fill_c, border_c=None):
        x, y = self._clamp_xy(x, y)
        fill_c = int(fill_c) & 15
        border_c = None if border_c is None else (int(border_c) & 15)

        target = self.buf[y][x]
        if target == fill_c:
            return
        if border_c is not None and target == border_c:
            return

        stack = [(x, y)]
        xmin = xmax = x
        ymin = ymax = y

        while stack:
            px, py = stack.pop()
            if not (0 <= px < self.w and 0 <= py < self.h):
                continue

            cur = self.buf[py][px]
            if cur == fill_c:
                continue
            if border_c is None:
                if cur != target:
                    continue
            else:
                if cur == border_c:
                    continue

            self.buf[py][px] = fill_c
            xmin, xmax = min(xmin, px), max(xmax, px)
            ymin, ymax = min(ymin, py), max(ymax, py)

            stack.append((px + 1, py))
            stack.append((px - 1, py))
            stack.append((px, py + 1))
            stack.append((px, py - 1))

        self._update_region(xmin, ymin, xmax, ymax)

    # --- GET/PUT sprite helpers ---
    def get_rect(self, x1, y1, x2, y2):
        xa, xb = sorted([int(x1), int(x2)])
        ya, yb = sorted([int(y1), int(y2)])
        xa, ya = self._clamp_xy(xa, ya)
        xb, yb = self._clamp_xy(xb, yb)
        w = xb - xa + 1
        h = yb - ya + 1
        data = [[self.buf[ya + yy][xa + xx] for xx in range(w)] for yy in range(h)]
        return {"w": w, "h": h, "data": data}

    def put_sprite(self, x, y, sprite, mode="PSET"):
        if not sprite:
            return
        x = int(x)
        y = int(y)
        w = int(sprite.get("w", 0))
        h = int(sprite.get("h", 0))
        data = sprite.get("data", [])

        xmin = self.w - 1
        ymin = self.h - 1
        xmax = 0
        ymax = 0
        touched = False

        mode = mode.upper().strip() if mode else "PSET"
        for yy in range(h):
            py = y + yy
            if not (0 <= py < self.h):
                continue
            row = data[yy]
            for xx in range(w):
                px = x + xx
                if not (0 <= px < self.w):
                    continue
                sp = int(row[xx]) & 15

                # Treat 0 as "transparent-ish" in PSET mode for nicer sprites
                if mode == "PSET":
                    if sp == 0:
                        continue
                    self.buf[py][px] = sp
                elif mode == "XOR":
                    self.buf[py][px] = (self.buf[py][px] ^ sp) & 15
                else:
                    # fallback: behave like PSET
                    if sp == 0:
                        continue
                    self.buf[py][px] = sp

                xmin, xmax = min(xmin, px), max(xmax, px)
                ymin, ymax = min(ymin, py), max(ymax, py)
                touched = True

        if touched:
            self._update_region(xmin, ymin, xmax, ymax)


# ==========================================================
# Arrays for DIM (1D/2D) + sprite storage in vars dict
# ==========================================================
class QArray:
    def __init__(self, bounds):
        """
        bounds: list of (low, high) tuples, 1D or 2D
        """
        self.bounds = [(int(lo), int(hi)) for (lo, hi) in bounds]
        if len(self.bounds) == 1:
            lo, hi = self.bounds[0]
            self.data = [0] * (hi - lo + 1)
        elif len(self.bounds) == 2:
            lo1, hi1 = self.bounds[0]
            lo2, hi2 = self.bounds[1]
            self.data = [[0] * (hi2 - lo2 + 1) for _ in range(hi1 - lo1 + 1)]
        else:
            raise ValueError("Only 1D/2D arrays supported")

    def _ix(self, i, dim):
        lo, hi = self.bounds[dim]
        ii = int(i) - lo
        if ii < 0 or int(i) > hi:
            # QBASIC would error; we clamp-safe to avoid crashing Gorilla
            ii = max(0, min((hi - lo), ii))
        return ii

    def get(self, idxs):
        if len(self.bounds) == 1:
            return self.data[self._ix(idxs[0], 0)]
        return self.data[self._ix(idxs[0], 0)][self._ix(idxs[1], 1)]

    def set(self, idxs, value):
        if len(self.bounds) == 1:
            self.data[self._ix(idxs[0], 0)] = value
        else:
            self.data[self._ix(idxs[0], 0)][self._ix(idxs[1], 1)] = value

# ==========================================================
# BASIC Interpreter with SUB/FUNCTION, GET/PUT, PEEK/POKE
# ==========================================================
class BasicInterpreter:
    def __init__(self, output_func, input_func, cls_func, yield_func=None):
        self.output = output_func
        self.input = input_func
        self.cls = cls_func
        self.yield_gui = yield_func or (lambda: None)

        self.vars = {}          # scalar variables and sprite objects
        self.arrays = {}        # DIM'd numeric arrays (1D/2D)
        self.labels = {}        # labels within current code block (for GOTO/GOSUB)
        self.data_items = []
        self.data_ptr = 0

        self.mem = {}           # PEEK/POKE minimal emu

        self.def_fns = {}       # DEF FNxxx -> (params, expr)

        self.subs = {}          # name -> {"params":[...], "body":[...]}
        self.funcs = {}         # name -> {"params":[...], "body":[...]}

        self.main = []          # main program lines

        self.gosub_stack = []   # (code_ref, pc)
        self.for_stack = []     # FOR frames

        self.fg = 7
        self.bg = 0

        self._last_key = ""

        self.fb = None

    # ---------------- parsing helpers ----------------
    def _strip_comment(self, line: str) -> str:
        if "'" in line:
            line = line.split("'", 1)[0]
        return line.rstrip()

    def _split_statements(self, line: str):
        parts, cur = [], []
        in_str = False
        for ch in line:
            if ch == '"':
                in_str = not in_str
                cur.append(ch)
            elif ch == ":" and not in_str:
                s = "".join(cur).strip()
                if s:
                    parts.append(s)
                cur = []
            else:
                cur.append(ch)
        s = "".join(cur).strip()
        if s:
            parts.append(s)
        return parts

    def _split_args(self, s: str):
        args, cur = [], []
        depth = 0
        in_str = False
        for ch in s:
            if ch == '"':
                in_str = not in_str
                cur.append(ch)
                continue
            if not in_str:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth = max(0, depth - 1)
                if ch == "," and depth == 0:
                    args.append("".join(cur).strip())
                    cur = []
                    continue
            cur.append(ch)
        if cur:
            args.append("".join(cur).strip())
        return args

    def _parse_param_list(self, p: str):
        p = p.strip()
        if p.startswith("(") and p.endswith(")"):
            p = p[1:-1]
        if not p.strip():
            return []
        return [x.strip().upper() for x in self._split_args(p) if x.strip()]

    def parse(self, source: str):
        # reset everything except runtime vars (so you can run same program fresh)
        self.subs.clear()
        self.funcs.clear()
        self.def_fns.clear()
        self.data_items.clear()
        self.data_ptr = 0
        self.main.clear()

        # pass 1: preprocess lines (keep order)
        raw_lines = []
        for raw in source.splitlines():
            line = self._strip_comment(raw)
            if not line.strip():
                continue
            if line.strip().upper().startswith("REM"):
                continue
            raw_lines.append(line.strip())

        i = 0
        while i < len(raw_lines):
            line = raw_lines[i]

            # ignore DECLARE SUB/FUNCTION
            if re.match(r"^\s*DECLARE\s+(SUB|FUNCTION)\b", line, flags=re.IGNORECASE):
                i += 1
                continue

            # optional line number: "1200 PRINT ..."
            mnum = re.match(r"^(\d+)\s+(.*)$", line)
            if mnum:
                line = mnum.group(2).strip()

            # SUB block
            msub = re.match(r"^SUB\s+([A-Za-z_][A-Za-z0-9_]*)\s*(\(.*\))?\s*$", line, flags=re.IGNORECASE)
            if msub:
                name = msub.group(1).upper()
                params = self._parse_param_list(msub.group(2) or "")
                body = []
                i += 1
                while i < len(raw_lines):
                    l = raw_lines[i]
                    l = self._strip_comment(l).strip()
                    if not l:
                        i += 1
                        continue
                    # strip optional line number inside block
                    mnum2 = re.match(r"^(\d+)\s+(.*)$", l)
                    if mnum2:
                        l = mnum2.group(2).strip()

                    if re.match(r"^END\s+SUB\b", l, flags=re.IGNORECASE):
                        break
                    body.append(l)
                    i += 1
                self.subs[name] = {"params": params, "body": body}
                i += 1
                continue

            # FUNCTION block
            mfun = re.match(r"^FUNCTION\s+([A-Za-z_][A-Za-z0-9_]*)\s*(\(.*\))?\s*$", line, flags=re.IGNORECASE)
            if mfun:
                name = mfun.group(1).upper()
                params = self._parse_param_list(mfun.group(2) or "")
                body = []
                i += 1
                while i < len(raw_lines):
                    l = raw_lines[i]
                    l = self._strip_comment(l).strip()
                    if not l:
                        i += 1
                        continue
                    mnum2 = re.match(r"^(\d+)\s+(.*)$", l)
                    if mnum2:
                        l = mnum2.group(2).strip()

                    if re.match(r"^END\s+FUNCTION\b", l, flags=re.IGNORECASE):
                        break
                    body.append(l)
                    i += 1
                self.funcs[name] = {"params": params, "body": body}
                i += 1
                continue

            # everything else goes to main
            self.main.append(line)
            i += 1

        # collect DATA across whole source (main + sub + funcs) like QB does
        def collect_data(lines):
            for l in lines:
                for st in self._split_statements(l):
                    if st.upper().startswith("DATA "):
                        items = st[5:].split(",")
                        self.data_items.extend(x.strip() for x in items)

        collect_data(self.main)
        for s in self.subs.values():
            collect_data(s["body"])
        for f in self.funcs.values():
            collect_data(f["body"])

    # ---------------- expression engine ----------------
    def _transform_arrays(self, expr: str):
        # A(i) -> ARR("A", i) only if DIM'd
        s = expr
        out = []
        i = 0
        while i < len(s):
            ch = s[i]
            if ch.isalpha() or ch == "_":
                j = i
                while j < len(s) and (s[j].isalnum() or s[j] in "_$#!&"):
                    j += 1
                name = s[i:j]
                k = j
                while k < len(s) and s[k].isspace():
                    k += 1
                if k < len(s) and s[k] == "(":
                    depth = 0
                    in_str = False
                    mpos = k
                    while mpos < len(s):
                        cc = s[mpos]
                        if cc == '"':
                            in_str = not in_str
                        elif not in_str:
                            if cc == "(":
                                depth += 1
                            elif cc == ")":
                                depth -= 1
                                if depth == 0:
                                    break
                        mpos += 1
                    if mpos < len(s) and s[mpos] == ")":
                        inside = s[k + 1:mpos]
                        up = name.upper()
                        if up in self.arrays:
                            out.append(f'ARR("{up}", {inside})')
                            i = mpos + 1
                            continue
                out.append(name)
                i = j
            else:
                out.append(ch)
                i += 1
        return "".join(out)

    def eval_expr(self, expr: str):
        expr = expr.strip()
        if not expr:
            return ""

        # string literal
        if expr.startswith('"') and expr.endswith('"') and len(expr) >= 2:
            return expr[1:-1]

        # numbers
        if re.fullmatch(r"[+-]?\d+(\.\d+)?", expr):
            return float(expr) if "." in expr else int(expr)

        # builtins
        def SQR(x): return math.sqrt(float(x))
        def SGN(x):
            x = float(x)
            return -1 if x < 0 else (1 if x > 0 else 0)
        def FIX(x):
            x = float(x)
            return math.floor(x) if x >= 0 else math.ceil(x)
        def TIMER(): return time.time()
        def RND(_=None): return random.random()

        def INKEY():
            k = self._last_key
            self._last_key = ""
            return k

        def ARR(name, *idxs):
            a = self.arrays.get(name.upper())
            if not a:
                return 0
            return a.get(idxs)

        def POINT(x, y):
            if not self.fb:
                return 0
            return self.fb.point(int(float(x)), int(float(y)))

        def PEEK(addr):
            return int(self.mem.get(int(float(addr)), 0))

        def DEF_FN_CALL(fn_name, *args):
            params, ex = self.def_fns[fn_name]
            old = {}
            for p, a in zip(params, args):
                old[p] = self.vars.get(p, None)
                self.vars[p] = a
            try:
                return self.eval_expr(ex)
            finally:
                for p in params:
                    if old[p] is None:
                        self.vars.pop(p, None)
                    else:
                        self.vars[p] = old[p]

        # function calls (QBASIC FUNCTION ... END FUNCTION)
        def CALL_FUNC(fname, *args):
            return self.call_function(fname, list(args))

        safe = {
            "__builtins__": {},
            "SIN": math.sin, "COS": math.cos, "TAN": math.tan, "ATN": math.atan,
            "ABS": abs, "INT": int, "FIX": FIX, "SQR": SQR, "SGN": SGN,
            "LOG": math.log, "EXP": math.exp,
            "TIMER": TIMER, "RND": RND, "INKEY": INKEY,
            "ARR": ARR, "POINT": POINT, "PEEK": PEEK,
        }

        # expose DEF FN as callables
        for fn_name in list(self.def_fns.keys()):
            safe[fn_name] = (lambda n: (lambda *a: DEF_FN_CALL(n, *a)))(fn_name)

        # expose real FUNCTIONS as callables
        for fn_name in list(self.funcs.keys()):
            safe[fn_name] = (lambda n: (lambda *a: CALL_FUNC(n, *a)))(fn_name)

        e = expr
        e = e.replace("^", "**")
        e = re.sub(r"\bMOD\b", "%", e, flags=re.IGNORECASE)
        e = e.replace("<>", "!=")
        e = re.sub(r"\bINKEY\$\b", "INKEY()", e, flags=re.IGNORECASE)
        e = re.sub(r"\bRND\s*\(", "RND(", e, flags=re.IGNORECASE)
        e = re.sub(r"\bRND\b", "RND()", e, flags=re.IGNORECASE)

        e = self._transform_arrays(e)

        # substitute simple variables (best-effort, avoids stomping function names)
        # Only replace tokens that exist in vars and are not followed by '('
        for k in sorted(self.vars.keys(), key=len, reverse=True):
            v = self.vars[k]
            if isinstance(v, dict) and "data" in v:
                continue  # sprite objects are not expression scalars
            rep = repr(v) if isinstance(v, str) else str(v)
            e = re.sub(r"\b" + re.escape(k) + r"\b(?!\s*\()", rep, e, flags=re.IGNORECASE)

        try:
            return eval(e, safe, {})
        except Exception:
            # fallback: try direct var
            up = expr.upper()
            if up in self.vars:
                return self.vars[up]
            return expr

    def eval_condition(self, cond: str) -> bool:
        cond = cond.strip()

        if re.search(r"\s+OR\s+", cond, re.IGNORECASE):
            return any(self.eval_condition(p) for p in re.split(r"\s+OR\s+", cond, flags=re.IGNORECASE))
        if re.search(r"\s+AND\s+", cond, re.IGNORECASE):
            return all(self.eval_condition(p) for p in re.split(r"\s+AND\s+", cond, flags=re.IGNORECASE))

        for op in (">=", "<=", "<>", ">", "<", "="):
            if op in cond:
                left, right = cond.split(op, 1)
                a = self.eval_expr(left)
                b = self.eval_expr(right)
                if op == "=": return a == b
                if op == ">=": return a >= b
                if op == "<=": return a <= b
                if op == ">": return a > b
                if op == "<": return a < b
                if op == "<>": return a != b

        return bool(self.eval_expr(cond))

    # ---------------- statements helpers ----------------
    def _parse_point(self, token: str):
        t = token.strip()
        if t.startswith("(") and t.endswith(")"):
            t = t[1:-1]
        parts = self._split_args(t)
        if len(parts) < 2:
            return 0, 0
        x = int(float(self.eval_expr(parts[0])))
        y = int(float(self.eval_expr(parts[1])))
        return x, y

    def assign(self, stmt: str):
        var, expr = stmt.split("=", 1)
        var = var.strip()
        expr = expr.strip()

        # array assignment A(i)=...
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_\$#!&]*)\s*\((.*)\)$", var)
        if m and m.group(1).upper() in self.arrays:
            name = m.group(1).upper()
            idxs = [int(float(self.eval_expr(a))) for a in self._split_args(m.group(2))]
            self.arrays[name].set(idxs, self.eval_expr(expr))
            return

        self.vars[var.upper()] = self.eval_expr(expr)

    def _do_print(self, payload: str):
        s = payload.strip()
        if s == "":
            self.output("")
            return

        # split by ; or , (QB style)
        parts = []
        cur = []
        in_str = False
        depth = 0
        seps = []

        for ch in s:
            if ch == '"':
                in_str = not in_str
                cur.append(ch)
                continue
            if not in_str:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth = max(0, depth - 1)
                if depth == 0 and ch in ";,":
                    parts.append("".join(cur).strip())
                    seps.append(ch)
                    cur = []
                    continue
            cur.append(ch)
        parts.append("".join(cur).strip())

        out = ""
        for i, p in enumerate(parts):
            if p:
                out += str(self.eval_expr(p))
            if i < len(seps) and seps[i] == ",":
                out += "\t"

        if s.endswith(";"):
            self.output(out, end="")
        else:
            self.output(out)

    # ---------------- CALL SUB / CALL FUNCTION ----------------
    def call_sub(self, name: str, arg_texts):
        name = name.upper()
        if name not in self.subs:
            raise RuntimeError(f"Undefined SUB: {name}")

        params = self.subs[name]["params"]
        body = self.subs[name]["body"]

        # ByRef-ish: map param->varname or temp name
        saved = {}
        bindings = {}
        for idx, p in enumerate(params):
            if idx >= len(arg_texts):
                # missing arg -> blank
                bindings[p] = None
                continue
            a = arg_texts[idx].strip()
            # if arg looks like a variable token, bind it; else evaluate and store temp
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_\$#!&]*", a):
                bindings[p] = a.upper()
            else:
                tmp = f"__TMPARG_{name}_{idx}"
                self.vars[tmp] = self.eval_expr(a)
                bindings[p] = tmp

        # Save original param vars (in caller scope)
        for p, ref in bindings.items():
            saved[p] = self.vars.get(p, None)
            # Inside SUB, the parameter name refers to the referenced var
            # We implement that by aliasing: set param var to current referenced value
            if ref is None:
                self.vars[p] = 0
            else:
                self.vars[p] = self.vars.get(ref, 0)

        # Execute body; after return copy param values back into bound vars (ByRef)
        self.run_block(body)

        for p, ref in bindings.items():
            if ref and ref.startswith("__TMPARG_"):
                continue
            if ref:
                self.vars[ref] = self.vars.get(p, 0)

        # restore original param names
        for p, old in saved.items():
            if old is None:
                self.vars.pop(p, None)
            else:
                self.vars[p] = old

    def call_function(self, name: str, arg_values):
        name = name.upper()
        if name not in self.funcs:
            raise RuntimeError(f"Undefined FUNCTION: {name}")

        params = self.funcs[name]["params"]
        body = self.funcs[name]["body"]

        saved = {}
        # bind params as values
        for i, p in enumerate(params):
            saved[p] = self.vars.get(p, None)
            self.vars[p] = arg_values[i] if i < len(arg_values) else 0

        # function result is stored in variable with function name (QBASIC behavior)
        saved_ret = self.vars.get(name, None)
        self.vars[name] = 0

        try:
            self.run_block(body, in_function=name)
            return self.vars.get(name, 0)
        finally:
            # restore
            if saved_ret is None:
                self.vars.pop(name, None)
            else:
                self.vars[name] = saved_ret

            for p, old in saved.items():
                if old is None:
                    self.vars.pop(p, None)
                else:
                    self.vars[p] = old

    # ---------------- Block runner (main/sub/func) ----------------
    def build_labels_for_block(self, lines):
        labels = {}
        idx = 0
        for raw in lines:
            line = raw.strip()

            # optional line number (still used in gorilla)
            mnum = re.match(r"^(\d+)\s+(.*)$", line)
            if mnum:
                labels[mnum.group(1)] = idx
                line = mnum.group(2).strip()

            # label form: Name:
            m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.*)$", line)
            if m:
                labels[m.group(1).upper()] = idx
                rest = m.group(2).strip()
                # label-only line points to next statement index (same idx), so store empty
                # We'll keep the statement text after ':' if present.
            idx += 1
        return labels

    def run_block(self, lines, in_function=None):
        self.labels = self.build_labels_for_block(lines)

        pc = 0
        while pc < len(lines):
            raw_line = lines[pc].strip()

            # optional line number: keep for label mapping, remove for execution
            mnum = re.match(r"^(\d+)\s+(.*)$", raw_line)
            if mnum:
                raw_line = mnum.group(2).strip()

            # label line: Label: statement
            mlab = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.*)$", raw_line)
            if mlab:
                raw_line = mlab.group(2).strip()
                if not raw_line:
                    pc += 1
                    self.yield_gui()
                    continue

            # Split on ':' for multiple statements per line
            stmts = self._split_statements(raw_line)

            jumped = False
            for stmt in stmts:
                if not stmt:
                    continue
                upper = stmt.strip().upper()

                # allow GUI to breathe (animations)
                self.yield_gui()

                # END / SYSTEM
                if upper in ("END", "SYSTEM"):
                    return

                # EXIT FUNCTION
                if in_function and upper == "EXIT FUNCTION":
                    return

                # DATA runtime no-op (we pre-collected)
                if upper.startswith("DATA "):
                    continue

                # DEF FN
                if upper.startswith("DEF FN"):
                    m = re.match(r"DEF\s+(FN[A-Za-z0-9_]+)\s*\((.*?)\)\s*=\s*(.+)$", stmt, re.IGNORECASE)
                    if m:
                        name = m.group(1).upper()
                        params = [p.strip().upper() for p in self._split_args(m.group(2)) if p.strip()]
                        expr = m.group(3).strip()
                        self.def_fns[name] = (params, expr)
                    continue

                # DEF SEG (ignore)
                if upper.startswith("DEF SEG"):
                    continue

                # POKE addr, value
                if upper.startswith("POKE "):
                    rest = stmt.strip()[4:].strip()
                    parts = self._split_args(rest)
                    if len(parts) >= 2:
                        addr = int(float(self.eval_expr(parts[0])))
                        val = int(float(self.eval_expr(parts[1])))
                        self.mem[addr] = val & 0xFF
                    continue

                # VIEW PRINT (ignore)
                if upper.startswith("VIEW PRINT"):
                    continue

                # PALETTE (ignore)
                if upper.startswith("PALETTE"):
                    continue

                # CLS / SCREEN / COLOR
                if upper.startswith("SCREEN"):
                    if self.fb:
                        self.fb.clear(self.bg)
                    continue

                if upper.startswith("COLOR"):
                    args = stmt[5:].strip()
                    parts = self._split_args(args)
                    if len(parts) >= 1 and parts[0]:
                        self.fg = int(float(self.eval_expr(parts[0]))) & 15
                    if len(parts) >= 2 and parts[1]:
                        self.bg = int(float(self.eval_expr(parts[1]))) & 15
                    if self.fb:
                        self.fb.set_bg(self.bg)
                    continue

                if upper == "CLS" or upper.startswith("CLS "):
                    self.cls()
                    continue

                # RANDOMIZE
                if upper.startswith("RANDOMIZE"):
                    if "TIMER" in upper:
                        random.seed(int(time.time() * 1000) & 0xFFFFFFFF)
                    else:
                        parts = stmt.split(None, 1)
                        if len(parts) == 2:
                            try:
                                random.seed(float(self.eval_expr(parts[1])))
                            except Exception:
                                random.seed()
                    continue

                # SOUND / PLAY
                if upper.startswith("SOUND"):
                    if winsound:
                        rest = stmt[5:].strip()
                        parts = self._split_args(rest)
                        if len(parts) >= 2:
                            try:
                                freq = int(float(self.eval_expr(parts[0])))
                                dur = float(self.eval_expr(parts[1]))
                                winsound.Beep(max(37, min(32767, freq)), int(max(1, dur * 60)))
                            except Exception:
                                pass
                    continue

                if upper.startswith("PLAY"):
                    # music string interpreter is optional; keep as safe no-op
                    continue

                def _strip_as_type(s: str) -> str:
                    # Removes trailing "AS <TYPE>" from a declaration chunk
                    return re.split(r"\bAS\b", s, maxsplit=1, flags=re.IGNORECASE)[0].strip()

                # DIM / DIM SHARED
                if upper.startswith("DIM "):
                    rest = stmt[3:].strip()
                    rest = re.sub(r"^\s*SHARED\s+", "", rest, flags=re.IGNORECASE)

                    decls = self._split_args(rest)
                    for d in decls:
                        d = d.strip()
                        m = re.match(r"^([A-Za-z_][A-Za-z0-9_\$#!&]*)\s*\((.*)\)$", d)
                        if m:
                            name = m.group(1).upper()
                            dim_parts = self._split_args(m.group(2))
                            bounds = []
                            for dpart in dim_parts:
                                dpart = dpart.strip()
                                mto = re.search(r"\bTO\b", dpart, flags=re.IGNORECASE)
                                if mto:
                                    lo_expr = dpart[:mto.start()].strip()
                                    hi_expr = dpart[mto.end():].strip()
                                    lo = int(float(self.eval_expr(lo_expr)))
                                    hi = int(float(self.eval_expr(hi_expr)))
                                    bounds.append((lo, hi))
                                else:
                                    # QBASIC: DIM A(10) means 0 TO 10
                                    hi = int(float(self.eval_expr(dpart)))
                                    bounds.append((0, hi))

                            self.arrays[name] = QArray(bounds)

                        else:
                            # scalar dim, e.g. DIM Foo$
                            nm = d.upper()
                            if nm not in self.vars:
                                self.vars[nm] = "" if nm.endswith("$") else 0
                    continue

                # READ / RESTORE
                if upper.startswith("RESTORE"):
                    self.data_ptr = 0
                    continue

                if upper.startswith("READ "):
                    rest = stmt[5:].strip()
                    targets = self._split_args(rest)
                    for t in targets:
                        if self.data_ptr >= len(self.data_items):
                            val = ""
                        else:
                            raw = self.data_items[self.data_ptr]
                            self.data_ptr += 1
                            if raw.startswith('"') and raw.endswith('"'):
                                val = raw[1:-1]
                            else:
                                try:
                                    val = float(raw) if "." in raw else int(raw)
                                except Exception:
                                    val = raw

                        t = t.strip()
                        m = re.match(r"^([A-Za-z_][A-Za-z0-9_\$#!&]*)\s*\((.*)\)$", t)
                        if m and m.group(1).upper() in self.arrays:
                            name = m.group(1).upper()
                            idxs = [int(float(self.eval_expr(a))) for a in self._split_args(m.group(2))]
                            self.arrays[name].set(idxs, val)
                        else:
                            self.vars[t.upper()] = val
                    continue

                # INPUT
                if upper.startswith("INPUT"):
                    rest = stmt.strip()[5:].lstrip()
                    prompt = "? "
                    if rest.startswith('"'):
                        qend = rest.find('"', 1)
                        if qend != -1:
                            prompt = rest[1:qend]
                            tail = rest[qend + 1:].lstrip()
                            tail = tail.lstrip(";").lstrip(",").strip()
                            rest = tail

                    vars_ = self._split_args(rest) if rest else []
                    for v in vars_:
                        name = v.strip().upper()
                        val = self.input(prompt + " ")
                        prompt = "? "
                        if name.endswith("$"):
                            self.vars[name] = val
                        else:
                            try:
                                self.vars[name] = float(val) if "." in val else int(val)
                            except Exception:
                                self.vars[name] = 0
                    continue

                # PRINT
                if upper.startswith("PRINT"):
                    self._do_print(stmt.strip()[5:].lstrip())
                    continue

                # Graphics: PSET/PRESET
                if upper.startswith("PSET"):
                    rest = stmt[4:].strip()
                    parts = self._split_args(rest)
                    p = parts[0] if parts else "(0,0)"
                    c = self.fg
                    if len(parts) >= 2 and parts[1]:
                        c = int(float(self.eval_expr(parts[1]))) & 15
                    if self.fb:
                        x, y = self._parse_point(p)
                        self.fb.pset(x, y, c)
                    continue

                if upper.startswith("PRESET"):
                    rest = stmt[6:].strip()
                    parts = self._split_args(rest)
                    p = parts[0] if parts else "(0,0)"
                    c = self.bg
                    if len(parts) >= 2 and parts[1]:
                        c = int(float(self.eval_expr(parts[1]))) & 15
                    if self.fb:
                        x, y = self._parse_point(p)
                        self.fb.pset(x, y, c)
                    continue

                # LINE
                if upper.startswith("LINE"):
                    if not self.fb:
                        continue
                    s = stmt.strip()[4:].strip()
                    if "-" not in s:
                        continue
                    left, rest = s.split("-", 1)
                    p1 = left.strip()
                    rest = rest.strip()
                    if ")" not in rest:
                        continue
                    idx = rest.find(")")
                    p2 = rest[:idx + 1].strip()
                    tail = rest[idx + 1:].lstrip()

                    x1, y1 = self._parse_point(p1)
                    x2, y2 = self._parse_point(p2)

                    color = self.fg
                    mode = ""
                    if tail.startswith(","):
                        tail = tail[1:].strip()
                        parts = self._split_args(tail)
                        if len(parts) >= 1 and parts[0]:
                            color = int(float(self.eval_expr(parts[0]))) & 15
                        if len(parts) >= 2:
                            mode = parts[1].strip().upper()

                    if mode == "B":
                        self.fb.line(x1, y1, x2, y2, color, box=True, fill=False)
                    elif mode == "BF":
                        self.fb.line(x1, y1, x2, y2, color, box=True, fill=True)
                    else:
                        self.fb.line(x1, y1, x2, y2, color, box=False)
                    continue

                # CIRCLE (supports ... , , , , , F for fill)
                if upper.startswith("CIRCLE"):
                    if not self.fb:
                        continue
                    rest = stmt.strip()[6:].strip()
                    if "(" not in rest or ")" not in rest:
                        continue
                    p0 = rest.find("(")
                    p1 = rest.find(")", p0)
                    if p1 == -1:
                        continue
                    point_text = rest[p0:p1+1]
                    after = rest[p1+1:].strip()
                    if after.startswith(","):
                        after = after[1:].strip()

                    x, y = self._parse_point(point_text)
                    args = self._split_args(after) if after else []
                    if not args:
                        continue
                    r = float(self.eval_expr(args[0]))
                    color = self.fg
                    if len(args) >= 2 and args[1]:
                        color = int(float(self.eval_expr(args[1]))) & 15

                    fill = False
                    if len(args) >= 6 and str(args[5]).strip().upper() == "F":
                        fill = True

                    self.fb.circle(x, y, r, color, fill=fill)
                    continue

                # PAINT
                if upper.startswith("PAINT"):
                    if not self.fb:
                        continue
                    rest = stmt[5:].strip()
                    parts = self._split_args(rest)
                    if not parts:
                        continue
                    x, y = self._parse_point(parts[0])
                    fill = self.fg if len(parts) < 2 else int(float(self.eval_expr(parts[1]))) & 15
                    border = None
                    if len(parts) >= 3 and parts[2]:
                        border = int(float(self.eval_expr(parts[2]))) & 15
                    self.fb.paint(x, y, fill, border)
                    continue

                # GET (x1,y1)-(x2,y2), Var
                if upper.startswith("GET"):
                    if not self.fb:
                        continue
                    # GET (a,b)-(c,d), VarName
                    s = stmt.strip()[3:].strip()
                    if "-" not in s:
                        continue
                    left, rest = s.split("-", 1)
                    p1 = left.strip()
                    rest = rest.strip()
                    if ")" not in rest:
                        continue
                    idx = rest.find(")")
                    p2 = rest[:idx + 1].strip()
                    tail = rest[idx + 1:].lstrip()
                    if tail.startswith(","):
                        tail = tail[1:].strip()
                    varname = tail.strip().upper()
                    x1, y1 = self._parse_point(p1)
                    x2, y2 = self._parse_point(p2)
                    self.vars[varname] = self.fb.get_rect(x1, y1, x2, y2)
                    continue

                # PUT (x,y), Var, MODE
                if upper.startswith("PUT"):
                    if not self.fb:
                        continue
                    s = stmt.strip()[3:].strip()
                    # Expect: (x,y), Var, MODE
                    parts = self._split_args(s)
                    if len(parts) < 2:
                        continue
                    x, y = self._parse_point(parts[0])
                    varname = parts[1].strip().upper()
                    mode = "PSET"
                    if len(parts) >= 3 and parts[2]:
                        mode = parts[2].strip().upper()
                    sprite = self.vars.get(varname)
                    if isinstance(sprite, dict) and "data" in sprite:
                        self.fb.put_sprite(x, y, sprite, mode=mode)
                    continue

                # FOR / NEXT
                if upper.startswith("FOR "):
                    body = stmt.strip()[3:].strip()  # after FOR

                    # split var = rest
                    if "=" not in body:
                        raise RuntimeError(f"Bad FOR syntax: {stmt}")
                    var_part, rhs = body.split("=", 1)
                    var = var_part.strip().upper()
                    rhs = rhs.strip()

                    # split STEP if present (last STEP wins, QBASIC style is tolerant)
                    step_val = 1.0
                    mstep = re.search(r"\bSTEP\b", rhs, flags=re.IGNORECASE)
                    if mstep:
                        before = rhs[:mstep.start()].strip()
                        step_expr = rhs[mstep.end():].strip()
                        rhs = before
                        step_val = float(self.eval_expr(step_expr))

                    # split TO (must exist)
                    mto = re.search(r"\bTO\b", rhs, flags=re.IGNORECASE)
                    if not mto:
                        raise RuntimeError(f"Bad FOR syntax (missing TO): {stmt}")

                    start_expr = rhs[:mto.start()].strip()
                    end_expr = rhs[mto.end():].strip()

                    start = float(self.eval_expr(start_expr))
                    end = float(self.eval_expr(end_expr))

                    self.vars[var] = start
                    self.for_stack.append({
                        "var": var,
                        "end": end,
                        "step": step_val,
                        "loop_pc": pc + 1  # jump back to AFTER FOR header
                    })
                    continue

                if upper.startswith("NEXT"):
                    if self.for_stack:
                        loop = self.for_stack[-1]
                        var = loop["var"]
                        self.vars[var] = float(self.vars.get(var, 0)) + float(loop["step"])
                        cur = float(self.vars[var])
                        end = float(loop["end"])
                        step = float(loop["step"])
                        keep = (step >= 0 and cur <= end) or (step < 0 and cur >= end)
                        if keep:
                            pc = loop["loop_pc"]
                            jumped = True
                            break
                        else:
                            self.for_stack.pop()
                    continue

                # IF ... THEN ...
                if upper.startswith("IF "):
                    if " THEN " in upper:
                        cond_part, then_part = re.split(r"\bTHEN\b", stmt, maxsplit=1, flags=re.IGNORECASE)
                        cond = cond_part[2:].strip()
                        then_stmt = then_part.strip()
                        if self.eval_condition(cond):
                            # THEN <label or number>
                            if re.fullmatch(r"\d+", then_stmt.strip()):
                                tgt = then_stmt.strip()
                                if tgt not in self.labels:
                                    raise RuntimeError(f"Undefined label: {tgt}")
                                pc = self.labels[tgt]
                                jumped = True
                                break
                            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", then_stmt.strip()):
                                tgt = then_stmt.strip().upper()
                                if tgt not in self.labels:
                                    raise RuntimeError(f"Undefined label: {tgt}")
                                pc = self.labels[tgt]
                                jumped = True
                                break

                            # inline THEN statement
                            # (best effort; enough for gorilla’s IF ... THEN CALL/PRINT/LET)
                            self._exec_one_inline(then_stmt)
                    continue

                # GOTO / GOSUB / RETURN
                if upper.startswith("GOTO "):
                    tgt = stmt.strip()[5:].strip()
                    key = tgt.upper()
                    if tgt.isdigit():
                        key = tgt
                    if key not in self.labels:
                        raise RuntimeError(f"Undefined label: {tgt}")
                    pc = self.labels[key]
                    jumped = True
                    break

                if upper.startswith("GOSUB "):
                    tgt_raw = stmt.strip()[6:].strip()
                    key = tgt_raw.upper()
                    if tgt_raw.isdigit():
                        key = tgt_raw

                    # Normal GOSUB to a label/line number
                    if key in self.labels:
                        self.gosub_stack.append((lines, pc))
                        pc = self.labels[key]
                        jumped = True
                        break

                    # Compatibility: if there's a SUB with this name, treat it like CALL
                    if key in self.subs:
                        self.call_sub(key, [])
                        continue

                    raise RuntimeError(f"Undefined label/SUB: {tgt_raw}")


                if upper == "RETURN":
                    if self.gosub_stack:
                        _lines, retpc = self.gosub_stack.pop()
                        pc = retpc
                        jumped = True
                        break
                    continue

                # CALL <sub> ...
                if upper.startswith("CALL "):
                    rest = stmt.strip()[5:].strip()
                    # CALL Name args...
                    m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*(.*)$", rest)
                    if m:
                        nm = m.group(1).upper()
                        argstr = m.group(2).strip()
                        arg_texts = self._split_args(argstr) if argstr else []
                        self.call_sub(nm, arg_texts)
                    continue

                # Bare SUB call: Intro   or GetInputs A$,B$,N
                msubcall = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*(.*)$", stmt.strip())
                if msubcall:
                    nm = msubcall.group(1).upper()
                    if nm in self.subs:
                        argstr = msubcall.group(2).strip()
                        arg_texts = self._split_args(argstr) if argstr else []
                        self.call_sub(nm, arg_texts)
                        continue

                # LET / assignment
                if upper.startswith("LET "):
                    self.assign(stmt[3:].strip())
                    continue

                if "=" in stmt and not upper.startswith("IF "):
                    self.assign(stmt)
                    continue

                # unknown -> ignore

            if not jumped:
                pc += 1

        return

    def _exec_one_inline(self, stmt: str):
        s = stmt.strip()
        u = s.upper()
        if u.startswith("PRINT"):
            self._do_print(s[5:].lstrip())
            return
        if u.startswith("GOTO "):
            tgt = s[5:].strip()
            key = tgt.upper()
            if tgt.isdigit():
                key = tgt
            if key not in self.labels:
                raise RuntimeError(f"Undefined label: {tgt}")
            # inline doesn't have direct pc access; caller handles pc change for THEN
            return
        if u.startswith("CALL "):
            rest = s[5:].strip()
            m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*(.*)$", rest)
            if m:
                nm = m.group(1).upper()
                argstr = m.group(2).strip()
                arg_texts = self._split_args(argstr) if argstr else []
                self.call_sub(nm, arg_texts)
            return
        if "=" in s:
            self.assign(s)

    def run(self):
        self.run_block(self.main)


# ==========================================================
# Classic QBASIC-style Editor UI (tkinter)
# ==========================================================
class ClassicQBasicEditor:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("MS-DOS Editor")
        self.root.geometry("920x600")
        self.root.configure(bg="black")

        # QBASIC-ish colors
        self.C_MENU = "#00AAAA"
        self.C_MENU_HI = "#00BBBB"
        self.C_EDITOR = "#0000AA"
        self.C_TEXT = "#FFFFFF"

        self.font_menu = ("Courier New", 11)
        self.font_text = ("Courier New", 12)

        self.current_file = None
        self.modified = False
        self.dropdown = None

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.mainloop()

    def _build_ui(self):
        # Menu bar
        self.menu_bar = tk.Frame(self.root, bg=self.C_MENU, height=28)
        self.menu_bar.pack(side="top", fill="x")

        self.menu_items = ["File", "Edit", "Search", "Run", "Options", "Help"]
        self.menu_buttons = {}

        for name in self.menu_items:
            b = tk.Label(
                self.menu_bar,
                text=name,
                bg=self.C_MENU,
                fg="black",
                font=self.font_menu,
                padx=18,
                pady=5
            )
            b.pack(side="left")
            b.bind("<Button-1>", lambda e, n=name: self._show_menu(n))
            self.menu_buttons[name] = b

        # Editor
        self.text = tk.Text(
            self.root,
            bg=self.C_EDITOR,
            fg=self.C_TEXT,
            insertbackground=self.C_TEXT,
            font=self.font_text,
            borderwidth=0,
            highlightthickness=0,
            undo=True,
            wrap="none"
        )
        self.text.pack(side="top", fill="both", expand=True)
        self.text.bind("<<Modified>>", self._on_modified)

        # Status bar
        self.status = tk.Frame(self.root, bg=self.C_MENU, height=24)
        self.status.pack(side="bottom", fill="x")

        self.status_left = tk.Label(
            self.status,
            text="F5=Run   F1=Help",
            bg=self.C_MENU,
            fg="black",
            font=self.font_menu,
            padx=10
        )
        self.status_left.pack(side="left")

        self.status_right = tk.Label(
            self.status,
            text="",
            bg=self.C_MENU,
            fg="black",
            font=self.font_menu,
            padx=10
        )
        self.status_right.pack(side="right")

        # Hotkeys
        self.root.bind("<F5>", lambda e: self.run_program())
        self.root.bind("<F1>", lambda e: self._about())

    def _set_status(self, msg):
        self.status_right.config(text=msg)

    def _on_modified(self, _evt=None):
        if self.text.edit_modified():
            self.modified = True
            self.text.edit_modified(False)

    def _close_dropdown(self):
        if self.dropdown:
            self.dropdown.destroy()
            self.dropdown = None

    def _menu_defs(self):
        return {
            "File": [
                ("New", self.new_file),
                ("Open...", self.open_file),
                ("Save", self.save_file),
                ("Save As...", self.save_as),
                ("Exit", self._on_close),
            ],
            "Edit": [
                ("Cut", lambda: self.text.event_generate("<<Cut>>")),
                ("Copy", lambda: self.text.event_generate("<<Copy>>")),
                ("Paste", lambda: self.text.event_generate("<<Paste>>")),
                ("Select All", lambda: self.text.tag_add("sel", "1.0", "end")),
            ],
            "Search": [
                ("Find...", self.find_text),
            ],
            "Run": [
                ("Run", self.run_program),
            ],
            "Options": [
                ("(placeholder)", lambda: self._set_status("Options not implemented yet")),
            ],
            "Help": [
                ("Help", self._about),
            ],
        }

    def _show_menu(self, name):
        defs = self._menu_defs()
        items = defs.get(name, [])

        if self.dropdown and getattr(self.dropdown, "_menu_name", "") == name:
            self._close_dropdown()
            return

        self._close_dropdown()

        bx = self.menu_buttons[name].winfo_rootx() - self.root.winfo_rootx()
        by = self.menu_bar.winfo_height()

        self.dropdown = tk.Frame(
            self.root,
            bg=self.C_MENU,
            bd=0,
            highlightthickness=1,
            highlightbackground=self.C_TEXT
        )
        self.dropdown._menu_name = name
        self.dropdown.place(x=bx, y=by)

        for label, cmd in items:
            row = tk.Label(
                self.dropdown,
                text=label,
                bg=self.C_MENU,
                fg="black",
                font=self.font_menu,
                anchor="w",
                padx=10,
                pady=6,
                width=14
            )
            row.pack(fill="x")
            row.bind("<Enter>", lambda e, r=row: r.config(bg=self.C_MENU_HI))
            row.bind("<Leave>", lambda e, r=row: r.config(bg=self.C_MENU))
            row.bind("<Button-1>", lambda e, c=cmd: (self._close_dropdown(), c()))

        self.root.bind("<Button-1>", self._click_off_close, add="+")

    def _click_off_close(self, event):
        if not self.dropdown:
            return
        x, y = event.x_root, event.y_root
        dx0 = self.dropdown.winfo_rootx()
        dy0 = self.dropdown.winfo_rooty()
        dx1 = dx0 + self.dropdown.winfo_width()
        dy1 = dy0 + self.dropdown.winfo_height()

        mx0 = self.menu_bar.winfo_rootx()
        my0 = self.menu_bar.winfo_rooty()
        mx1 = mx0 + self.menu_bar.winfo_width()
        my1 = my0 + self.menu_bar.winfo_height()

        inside_dropdown = (dx0 <= x <= dx1 and dy0 <= y <= dy1)
        inside_menu = (mx0 <= x <= mx1 and my0 <= y <= my1)
        if not inside_dropdown and not inside_menu:
            self._close_dropdown()

    # ---------------- File ops ----------------
    def _maybe_save(self):
        if not self.modified:
            return True
        r = messagebox.askyesnocancel("Unsaved changes", "Save changes?")
        if r is None:
            return False
        if r is True:
            return self.save_file()
        return True

    def new_file(self):
        if not self._maybe_save():
            return
        self.text.delete("1.0", "end")
        self.current_file = None
        self.modified = False
        self._set_status("New file")

    def open_file(self):
        if not self._maybe_save():
            return
        fn = filedialog.askopenfilename(filetypes=[("BASIC files", "*.bas *.BAS"), ("All files", "*.*")])
        if not fn:
            return
        with open(fn, "r", encoding="utf-8", errors="ignore") as f:
            self.text.delete("1.0", "end")
            self.text.insert("1.0", f.read())
        self.current_file = fn
        self.modified = False
        self._set_status(os.path.basename(fn))

    def save_file(self):
        if not self.current_file:
            return self.save_as()
        with open(self.current_file, "w", encoding="utf-8") as f:
            f.write(self.text.get("1.0", "end-1c"))
        self.modified = False
        self._set_status("Saved")
        return True

    def save_as(self):
        fn = filedialog.asksaveasfilename(defaultextension=".bas", filetypes=[("BASIC files", "*.bas"), ("All files", "*.*")])
        if not fn:
            return False
        self.current_file = fn
        return self.save_file()

    # ---------------- Search ----------------
    def find_text(self):
        top = tk.Toplevel(self.root)
        top.title("Find")
        top.configure(bg=self.C_EDITOR)

        tk.Label(top, text="Find:", bg=self.C_EDITOR, fg=self.C_TEXT, font=self.font_menu).pack(padx=10, pady=(10, 2))
        ent = tk.Entry(top, font=self.font_menu)
        ent.pack(padx=10, pady=6, fill="x")
        ent.focus_set()

        def do_find():
            needle = ent.get()
            if not needle:
                return
            self.text.tag_remove("find", "1.0", "end")
            idx = self.text.search(needle, "1.0", stopindex="end", nocase=True)
            if idx:
                end = f"{idx}+{len(needle)}c"
                self.text.tag_add("find", idx, end)
                self.text.tag_config("find", background="#FFFF55", foreground="#000000")
                self.text.see(idx)
                self._set_status(f"Found: {needle}")
            else:
                self._set_status("Not found")

        tk.Button(top, text="Find", command=do_find).pack(padx=10, pady=(0, 10))

    # ---------------- Help ----------------
    def _about(self):
        messagebox.showinfo(
            "Help",
            "Classic QBASIC-style editor + BASIC runner.\n\n"
            "F5 = Run\nF1 = Help\n\n"
            "Supports SUB/FUNCTION + GET/PUT sprites (GORILLAS.BAS)."
        )

    # ---------------- Run ----------------
    def run_program(self):
        src = self.text.get("1.0", "end-1c")

        win = tk.Toplevel(self.root)
        win.title("Program Output")
        win.configure(bg="black")
        win.geometry("900x650")

        # Bring to front immediately (and release topmost shortly after)
        win.update_idletasks()
        win.lift()
        try:
            win.attributes("-topmost", True)
            win.after(50, lambda: win.attributes("-topmost", False))
        except Exception:
            pass

        # graphics
        gfx_frame = tk.Frame(win, bg="black")
        gfx_frame.pack(padx=8, pady=8)
        fb = FrameBuffer(gfx_frame, 640, 400, bg_index=0)

        # output
        out_box = tk.Text(win, bg="#000000", fg="#FFFFFF", insertbackground="#FFFFFF", font=("Courier New", 12), height=10)
        out_box.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        # input
        entry = tk.Entry(win, bg="#000000", fg="#FFFFFF", insertbackground="#FFFFFF", font=("Courier New", 12))
        entry.pack(fill="x", padx=8, pady=(0, 8))

        def out(text, end="\n"):
            out_box.insert("end", str(text) + end)
            out_box.see("end")
            win.update_idletasks()

        input_queue = {"value": None}

        def on_enter(_=None):
            input_queue["value"] = entry.get()
            entry.delete(0, "end")

        entry.bind("<Return>", on_enter)

        def inp(prompt=""):
            if prompt:
                out(prompt, end="")
            input_queue["value"] = None
            entry.focus_set()
            while input_queue["value"] is None:
                win.update()
                time.sleep(0.01)
            return input_queue["value"]

        def cls():
            out_box.delete("1.0", "end")
            # keep text legible if program changes colors
            out_box.configure(bg=QBASIC_COLORS.get(interp.bg, "#000000"),
                              fg=QBASIC_COLORS.get(interp.fg, "#FFFFFF"))
            fb.clear(interp.bg)

        def yield_gui():
            # Key to animations & responsiveness
            win.update()
            time.sleep(0.001)

        interp = BasicInterpreter(output_func=out, input_func=inp, cls_func=cls, yield_func=yield_gui)
        interp.fb = fb

        def on_key(event):
            if event.char:
                interp._last_key = event.char
        win.bind("<Key>", on_key)

        # show window now
        win.update()
        time.sleep(0.05)

        try:
            interp.parse(src)
            interp.run()
            out("[Program completed]")
        except Exception as e:
            out(f"?RUNTIME ERROR: {e}")

    def _on_close(self):
        if not self._maybe_save():
            return
        self.root.destroy()


if __name__ == "__main__":
    ClassicQBasicEditor()
