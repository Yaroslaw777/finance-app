"""Метрики коду: LOC (без порожніх рядків і коментарів) та цикломатична складність."""
import ast, io, pathlib, tokenize, sys


def loc(path):
    src = path.read_text(encoding="utf8")
    doc_lines = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and node.body \
           and isinstance(node.body[0], ast.Expr) and isinstance(getattr(node.body[0], "value", None), ast.Constant) \
           and isinstance(node.body[0].value.value, str):
            d = node.body[0]
            doc_lines.update(range(d.lineno, d.end_lineno + 1))
    n = 0
    for i, line in enumerate(src.splitlines(), 1):
        s = line.strip()
        if s and not s.startswith("#") and i not in doc_lines:
            n += 1
    return n


def cc(fn):
    c = 1
    for n in ast.walk(fn):
        if isinstance(n, (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.IfExp, ast.comprehension, ast.Assert)):
            c += 1
        elif isinstance(n, ast.BoolOp):
            c += len(n.values) - 1
    return c


rows, funcs = {}, []
for p in sorted(pathlib.Path("app").rglob("*.py")):
    if p.name == "__init__.py" and p.stat().st_size == 0:
        continue
    tree = ast.parse(p.read_text(encoding="utf8"))
    nf = 0
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef):
            nf += 1
            funcs.append((cc(n), n.name, str(p)))
    mod = p.parts[2] if len(p.parts) > 3 else "core"
    r = rows.setdefault(mod, [0, 0, 0])
    r[0] += 1; r[1] += loc(p); r[2] += nf
print("MODULE;FILES;LOC;FUNCS")
for m, (f, l, n) in rows.items():
    print(f"{m};{f};{l};{n}")
print("TOTAL;", sum(r[0] for r in rows.values()), sum(r[1] for r in rows.values()), sum(r[2] for r in rows.values()))
t = sum(loc(p) for p in pathlib.Path("tests").glob("*.py"))
print("TESTS_LOC;", t)
vals = [c for c, *_ in funcs]
print("CC avg %.2f max %d n=%d" % (sum(vals) / len(vals), max(vals), len(vals)))
print("TOP:")
for c, n, f in sorted(funcs, reverse=True)[:6]:
    print(c, n, f)
print("over avg+20%:", sum(1 for v in vals if v > sum(vals)/len(vals)*1.2))


# ---- веб-клієнт (HTML / CSS / JavaScript) ----
def web_loc(path):
    """Рядки коду без порожніх і без коментарів (// та /* */, <!-- -->)."""
    n, in_block = 0, False
    for line in path.read_text(encoding="utf8").splitlines():
        t = line.strip()
        if in_block:
            in_block = "*/" not in t and "-->" not in t
            continue
        if not t or t.startswith("//"):
            continue
        if t.startswith("/*") or t.startswith("<!--"):
            in_block = not ("*/" in t or "-->" in t)
            continue
        n += 1
    return n


print("WEB:")
total = 0
for p in sorted(pathlib.Path("web").rglob("*")):
    if p.suffix in (".js", ".css", ".html"):
        n = web_loc(p)
        total += n
        print(f"{p.as_posix()};{n}")
print("WEB_TOTAL;", total)
