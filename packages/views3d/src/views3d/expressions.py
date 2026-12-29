"""Small arithmetic grammar. Never compile or evaluate supplied Python."""

import ast
import math
import operator
from functools import lru_cache

OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
FUNCTIONS = {"min": (min, 2), "max": (max, 2), "sin": (math.sin, 1), "cos": (math.cos, 1),
             "sqrt": (math.sqrt, 1), "abs": (abs, 1)}


@lru_cache(maxsize=4096)
def expression_tree(text):
    try:
        tree = ast.parse(text, mode="eval").body
    except (SyntaxError, RecursionError) as exc:
        raise ValueError("Invalid arithmetic expression") from exc
    if sum(1 for _ in ast.walk(tree)) > 160:
        raise ValueError("Arithmetic expression exceeds 160 syntax nodes")
    return tree


def evaluate(expression, values):
    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) in (float, int):
            return node.value
        if isinstance(node, ast.Name) and node.id in values:
            return values[node.id]
        if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](visit(node.left), visit(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            return visit(node.operand) * (-1 if isinstance(node.op, ast.USub) else 1)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCTIONS:
            function, arity = FUNCTIONS[node.func.id]
            if not node.keywords and len(node.args) == arity:
                return function(*(visit(arg) for arg in node.args))
        raise ValueError("Unsupported arithmetic syntax or unknown parameter")

    try:
        result = float(visit(expression_tree(expression)) if isinstance(expression, str) else expression)
    except (ArithmeticError, ValueError, RecursionError) as exc:
        raise ValueError(f"Invalid expression {str(expression)[:120]}: {exc}") from exc
    if not math.isfinite(result) or abs(result) > 1e7:
        raise ValueError("Arithmetic result is nonfinite or exceeds scene bounds")
    return result


def vector(items, values):
    return [evaluate(value, values) for value in items]
