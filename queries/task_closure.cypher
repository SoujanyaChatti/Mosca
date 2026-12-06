// task_closure.cypher — a task plus all its not-done prerequisites (what "doing it" really takes).
// Inputs: $id. Outputs: ids (task first, then prerequisites), total effort_years.
MATCH (t:Task {id: $id})
OPTIONAL MATCH (t)-[:REQUIRES*1..]->(p:Task) WHERE p.status <> 'done'
WITH t, collect(DISTINCT p) AS pre
RETURN [t.id] + [n IN pre | n.id] AS ids, t.effort_years + reduce(s = 0.0, n IN pre | s + n.effort_years) AS effort
