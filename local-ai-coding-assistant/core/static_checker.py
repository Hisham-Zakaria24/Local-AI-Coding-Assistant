"""Rule-based checks for Python. Parses the code but never runs it."""
import ast
from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class Issue:
    line: int
    severity: str   # "High", "Medium" or "Low"
    message: str


def check_python(code: str) -> List[Issue]:
    try:
        tree = ast.parse(code)
        compile(code, "<input>", "exec")  # also catches e.g. 'return' outside function
    except SyntaxError as exc:
        return [Issue(exc.lineno or 1, "High", f"Syntax error: {exc.msg}")]
    except (ValueError, RecursionError, MemoryError) as exc:
        return [Issue(1, "High", f"Code could not be parsed: {exc}")]

    issues: List[Issue] = []
    imports = {}
    used = set()
    exports = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            issues.append(Issue(node.lineno, "Medium",
                                "Bare 'except:' hides errors. Catch a specific exception."))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            defaults = node.args.defaults + [d for d in node.args.kw_defaults if d]
            for d in defaults:
                if isinstance(d, (ast.List, ast.Dict, ast.Set)):
                    issues.append(Issue(d.lineno, "Medium",
                                        "Mutable default argument. Use None and create it inside."))
        elif isinstance(node, ast.Compare):
            operands = [node.left] + node.comparators
            for i, op in enumerate(node.ops):
                pair = operands[i:i + 2]
                if isinstance(op, (ast.Eq, ast.NotEq)) and any(
                        isinstance(x, ast.Constant) and x.value is None for x in pair):
                    issues.append(Issue(node.lineno, "Low",
                                        "Compare with None using 'is' or 'is not'."))
        elif isinstance(node, ast.Call) and any(
                k.arg == "shell" and isinstance(k.value, ast.Constant) and k.value.value is True
                for k in node.keywords):
            issues.append(Issue(node.lineno, "High",
                                "'shell=True' risks command injection with untrusted input."))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in ("eval", "exec"):
                issues.append(Issue(node.lineno, "High",
                                    f"'{node.func.id}' is dangerous with untrusted input."))
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) \
                and isinstance(node.value.value, str) and node.value.value \
                and any(isinstance(t, ast.Name) and any(
                    w in t.id.lower() for w in ("password", "secret", "api_key"))
                    for t in node.targets):
            issues.append(Issue(node.lineno, "High",
                                "Possible hardcoded secret. Use an environment variable."))
        elif isinstance(node, ast.ImportFrom) and node.module == "__future__":
            continue
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                if alias.name == "*":
                    issues.append(Issue(node.lineno, "Low", "Avoid wildcard imports."))
                else:
                    imports[alias.asname or alias.name.split(".")[0]] = node.lineno
        elif isinstance(node, ast.Name):
            used.add(node.id)

    # Names listed in __all__ count as used.
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets):
            exports.update(c.value for c in ast.walk(node.value)
                           if isinstance(c, ast.Constant) and isinstance(c.value, str))

    for name, line in imports.items():
        if name not in used and name not in exports:
            issues.append(Issue(line, "Low", f"Import '{name}' looks unused."))

    return sorted(issues, key=lambda i: (i.line, i.message))


def format_issues(issues: List[Issue]) -> str:
    return "\n".join(f"- Line {i.line} [{i.severity}]: {i.message}" for i in issues)
