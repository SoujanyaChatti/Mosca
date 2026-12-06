// tasks.cypher — all tasks with target, prerequisites, coupling and blocked connections.
// Inputs: none. Outputs: one row per task.
MATCH (t:Task)
OPTIONAL MATCH (t)-[:TARGETS]->(s:Service)
OPTIONAL MATCH (t)-[:REQUIRES]->(r:Task)
WITH t, s, collect(DISTINCT r.id) AS requires
OPTIONAL MATCH (t)-[:COUPLED_WITH]-(k:Task)
WITH t, s, requires, collect(DISTINCT k.id) AS coupled
OPTIONAL MATCH (c:Connection)-[:BLOCKED_BY]->(t)
RETURN t.id AS id, t.kind AS kind, t.description AS description, t.effort_years AS effort_years,
       t.status AS status, t.owner AS owner, t.applied AS applied, t.terminal AS terminal, t.prov AS prov,
       t.upgrade_to AS upgrade_to, t.sets_policy AS sets_policy, s.name AS target,
       requires, coupled, collect(DISTINCT c.id) AS blocks
ORDER BY id
