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


def resolve_forward(options, conflict, node_limit=4096, edges=None):
    """MRV with forward checking, preserving the discrete feasibility problem.

    Node budget counts attempted assignments, as in resolve. Pair evaluations
    are cached and separately reported; pruning itself is not a search node.
    No optimality claim, no continuous infeasibility certificate.
    """
    if type(node_limit) is not int or not 1<=node_limit<=4096:
        raise ValueError("invalid node budget")
    ids=sorted(options)
    if not ids or len(ids)>24 or any(not options[i] for i in ids):
        return dict(status="EMPTY_DOMAIN",selected=None,nodes=0,pair_checks=0)
    # Optional conservative graph: non-edges have no incompatible values.
    # Keep the original MRV tie break and value order, even on failure.
    adj=None
    if edges is not None:
        adj={i:set() for i in ids}
        for i,k in edges:
            if i==k or i not in adj or k not in adj:
                raise ValueError("invalid graph edge")
            adj[i].add(k);adj[k].add(i)
    selected={};cache={};nodes=0;exhausted=False
    def incompatible(i,a,j,b):
        key=(i,a,j,b) if i<j else (j,b,i,a)
        if key not in cache:
            cache[key]=bool(conflict(*key))
        return cache[key]
    def visit(domains):
        nonlocal nodes,exhausted
        if not domains:
            return True
        i=min(domains,key=lambda x:(len(domains[x]),x))
        for a in domains[i]:
            if nodes>=node_limit:
                exhausted=True
                return False
            nodes+=1
            reduced={}
            for k in sorted(domains):
                if k==i:
                    continue
                values=(domains[k] if adj is not None and k not in adj[i] else
                        tuple(b for b in domains[k] if not incompatible(i,a,k,b)))
                if not values:
                    break
                reduced[k]=values
            else:
                selected[i]=a
                if visit(reduced):
                    return True
                del selected[i]
                if exhausted:
                    return False
        return False
    feasible=visit({i:tuple(options[i]) for i in ids})
    return dict(status="FEASIBLE" if feasible else "SEARCH_BUDGET" if exhausted
                else "NO_FEASIBLE_DISCRETE_OPTION",
                selected={i:selected[i] for i in ids} if feasible else None,
                nodes=nodes,pair_checks=len(cache))


def resolve_sparse(options, conflict, edges, node_limit=4096):
    """Solve independent components of a conservative constraint graph.

    Caller must include every potentially incompatible pair. A missing edge
    is a proof obligation of the caller, not a heuristic. The global attempted
    assignment budget is shared across components. No partial result on failure.
    """
    if type(node_limit) is not int or not 1<=node_limit<=4096:
        raise ValueError("invalid node budget")
    ids=sorted(options)
    if not ids or len(ids)>24 or any(not options[i] for i in ids):
        return dict(status="EMPTY_DOMAIN",selected=None,nodes=0,pair_checks=0)
    adj={i:set() for i in ids}
    for i,k in edges:
        if i==k or i not in adj or k not in adj:
            raise ValueError("invalid graph edge")
        adj[i].add(k);adj[k].add(i)
    components=[];pending=set(ids)
    while pending:
        todo=[min(pending)];part=set()
        while todo:
            i=todo.pop()
            if i in part:
                continue
            part.add(i);todo.extend(sorted(adj[i]-part,reverse=True))
        pending-=part
        components.append(tuple(sorted(part)))
    # Constrained components before free agents; no revisiting an independent
    # feasible component if a different one is impossible.
    components.sort(key=lambda c:(-len(c),c))
    selected={};cache={};nodes=0;exhausted=False
    def incompatible(i,a,k,b):
        key=(i,a,k,b) if i<k else (k,b,i,a)
        if key not in cache:
            cache[key]=bool(conflict(*key))
        return cache[key]
    def visit(domains):
        nonlocal nodes,exhausted
        if not domains:
            return True
        i=min(domains,key=lambda x:(len(domains[x]),-len(adj[x]&domains.keys()),x))
        for a in domains[i]:
            if nodes>=node_limit:
                exhausted=True
                return False
            nodes+=1
            reduced={k:v for k,v in domains.items() if k!=i}
            for k in sorted(adj[i]&reduced.keys()):
                values=tuple(b for b in reduced[k] if not incompatible(i,a,k,b))
                if not values:
                    break
                reduced[k]=values
            else:
                selected[i]=a
                if visit(reduced):
                    return True
                del selected[i]
                if exhausted:
                    return False
        return False
    for part in components:
        if not visit({i:tuple(options[i]) for i in part}):
            return dict(status="SEARCH_BUDGET" if exhausted else "NO_FEASIBLE_DISCRETE_OPTION",
                        selected=None,nodes=nodes,pair_checks=len(cache))
    return dict(status="FEASIBLE",selected={i:selected[i] for i in ids},
                nodes=nodes,pair_checks=len(cache))
