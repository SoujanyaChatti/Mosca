// waves.cypher — Q4 input: each not-done task with its longest prerequisite depth.
// Inputs: none. Outputs: task, depth (0 = no undone prerequisites), effort, coupled tasks.
MATCH (t:Task) WHERE t.status <> 'done'
OPTIONAL MATCH p = (t)-[:REQUIRES*1..]->(r:Task) WHERE r.status <> 'done'
WITH t, max(coalesce(length(p), 0)) AS depth
OPTIONAL MATCH (t)-[:COUPLED_WITH]-(k:Task) WHERE k.status <> 'done'
RETURN t.id AS task, depth, t.effort_years AS effort, t.kind AS kind, collect(DISTINCT k.id) AS coupled
ORDER BY depth, task
