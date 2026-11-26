"""Simple size and complexity metrics for Python code."""
import ast
from typing import Dict, List

BRANCHES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler,
            ast.IfExp, ast.Assert, ast.comprehension)
SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def _complexity(node: ast.AST) -> int:
    total = 0
    for child in ast.iter_child_nodes(node):
        if isinstance(child, SCOPES):
            continue   # nested definitions are measured separately
        if isinstance(child, BRANCHES):
            total += 1
        if isinstance(child, ast.comprehension):
            total += len(child.ifs)
        if isinstance(child, ast.BoolOp):
            total += len(child.values) - 1
        if child.__class__.__name__ == "match_case":
            total += 1
        total += _complexity(child)
    return total


def function_report(code: str) -> List[Dict]:
    """Approximate cyclomatic complexity per function. Empty if code is invalid."""
    try:
        tree = ast.parse(code)
        rows = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                score = 1 + _complexity(node)
                level = "Simple" if score <= 5 else "Moderate" if score <= 10 else "Complex"
                rows.append({"Function": node.name, "Line": node.lineno,
                             "Complexity": score, "Level": level,
                             "Docstring": "Yes" if ast.get_docstring(node) else "No"})
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return []
    return sorted(rows, key=lambda r: r["Line"])


def line_counts(code: str) -> Dict[str, int]:
    lines = [x.strip() for x in code.splitlines()]
    return {"Total": len(lines), "Blank": sum(not x for x in lines),
            "Comment": sum(x.startswith("#") for x in lines)}
