"""Deterministic bounded joint choice, independent of vehicle geometry."""

def resolve(options, conflict, node_limit=4096):
    if type(node_limit) is not int or node_limit<1 or node_limit>4096:
        raise ValueError("invalid node budget")
    ids=sorted(options)
    if not ids or len(ids)>24 or any(not options[i] for i in ids):
        return dict(status="EMPTY_DOMAIN",selected=None,nodes=0)
    # Constrained agents first; stable IDs break ties. No partial state.
    order=sorted(ids,key=lambda i:(len(options[i]),i))
    selected={}; cache={}; nodes=0; exhausted=False
    def incompatible(i,a,j,b):
        key=(i,a,j,b) if i<j else (j,b,i,a)
        if key not in cache:
            cache[key]=bool(conflict(*key))
        return cache[key]
    def visit(k):
        nonlocal nodes,exhausted
        if k==len(order):
            return True
        i=order[k]
        for a in options[i]:
            if nodes>=node_limit:
                exhausted=True
                return False
            nodes+=1
            if any(incompatible(i,a,j,b) for j,b in selected.items()):
                continue
            selected[i]=a
            if visit(k+1):
                return True
            del selected[i]
            if exhausted:
                return False
        return False
    if visit(0):
        return dict(status="FEASIBLE",selected={i:selected[i] for i in ids},nodes=nodes)
    return dict(status="SEARCH_BUDGET" if exhausted else "NO_FEASIBLE_DISCRETE_OPTION",selected=None,nodes=nodes)
