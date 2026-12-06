// critical_path.cypher — the longest remaining prerequisite chain behind one task.
// Inputs: $id (task id). Outputs: chain (task ids, task first), y (sum of remaining effort_years).
MATCH p = (t:Task {id: $id})-[:REQUIRES*0..]->(leaf:Task) WHERE NOT (leaf)-[:REQUIRES]->()
RETURN [n IN nodes(p) WHERE n.status <> 'done' | n.id] AS chain,
       reduce(s = 0.0, n IN nodes(p) | s + CASE WHEN n.status = 'done' THEN 0.0 ELSE n.effort_years END) AS y
ORDER BY y DESC LIMIT 1
