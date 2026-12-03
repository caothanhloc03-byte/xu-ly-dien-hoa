import sys, json
print(json.dumps({"ok":True,"v":"ready"}),flush=True)
for l in sys.stdin:
    r=json.loads(l); op=r["op"]
    v={"exec":True,"str":"Book1","var":9.5,"vis":True,"put":True,"exit":True}[op]
    if op=="put": v = open(r["f"]).read().count("\n")
    print(json.dumps({"ok":True,"v":v}),flush=True)
    if op=="exit": break
