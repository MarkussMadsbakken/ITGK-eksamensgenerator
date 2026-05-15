import sys, ast, json

code = sys.stdin.read()
tree = ast.parse(code)

print(json.dumps({"valid": True}))