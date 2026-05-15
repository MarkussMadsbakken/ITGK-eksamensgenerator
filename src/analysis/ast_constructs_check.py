import ast, json, sys

ALLOWED_NODES = {
    # Statements
    ast.FunctionDef, ast.Return, ast.Assign, ast.AugAssign,
    ast.If, ast.For, ast.While, ast.Break, ast.Continue,
    ast.Pass, ast.Expr, ast.Delete,
    ast.Try, ast.ExceptHandler, ast.Raise,
    # Expressions
    ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare,
    ast.Call, ast.Constant, ast.Name, ast.Attribute,
    ast.List, ast.Dict, ast.Tuple, ast.Set,
    ast.Subscript, ast.Index, ast.Slice,
    # Misc
    ast.Module, ast.Load, ast.Store, ast.Del,
    ast.arguments, ast.arg,
    ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Mod, ast.FloorDiv, ast.Pow,
    ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
    ast.And, ast.Or, ast.Not, ast.USub,

    # imports and joined strings
    ast.JoinedStr, ast.Import, ast.ImportFrom, ast.alias, ast.With, ast.withitem, 
    ast.In, ast.IfExp, ast.keyword, ast.FormattedValue, ast.NotIn, ast.Is, ast.IsNot
}

ALLOWED_EXCEPTIONS = {
    "SyntaxError", "NameError", "ZeroDivisionError",
    "IndexError", "ValueError", "TypeError", "FileNotFoundError",
    "Exception",  "KeyError"
}

code = sys.stdin.read()
tree = ast.parse(code)

ALLOWED_IMPORTS = {
    "math", "random", "string", "datetime", "numpy", "matplotlib", "matplotlib.pyplot"
}

def get_exception_names(node_type) -> list[str]:
    if isinstance(node_type, ast.Name):
        return [node_type.id]
    elif isinstance(node_type, ast.Attribute):
        return [f"{node_type.value.id}.{node_type.attr}"]
    elif isinstance(node_type, ast.Tuple):
        names = []
        for elt in node_type.elts:
            names.extend(get_exception_names(elt))
        return names
    return []

disallowed = []
for node in ast.walk(tree):
    if isinstance(node, ast.ExceptHandler):
        for exception_name in get_exception_names(node.type):
            if exception_name not in ALLOWED_EXCEPTIONS:
                disallowed.append({
                    "type": "DisallowedException",
                    "details": exception_name,
                    "lineno": node.lineno
                })
    elif isinstance(node, ast.Raise):
        # Optionally check raised exception types too
        if isinstance(node.exc, ast.Call) and isinstance(node.exc.func, ast.Name):
            if node.exc.func.id not in ALLOWED_EXCEPTIONS:
                disallowed.append({
                    "type": "DisallowedRaise",
                    "details": node.exc.func.id,
                    "lineno": node.lineno
                })
    elif isinstance(node, ast.ImportFrom):
        if node.module not in ALLOWED_IMPORTS:
            disallowed.append({
                "type": "ImportFrom",
                "details": node.module,
                "lineno": node.lineno
            })
    elif type(node) not in ALLOWED_NODES:
        entry = {"type": type(node).__name__}
        if hasattr(node, "lineno"):
            entry["lineno"] = node.lineno
        disallowed.append(entry)

print(json.dumps({"disallowed_constructs": disallowed}))