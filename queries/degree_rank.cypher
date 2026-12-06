// degree_rank.cypher — naive baseline for Q3: rank candidate tasks by how many non-PQ
// connections they (directly) unblock. Candidates are terminal tasks not yet done.
// Inputs: none. Outputs: task, connections blocked, degree.
MATCH (t:Task {terminal: true}) WHERE t.status <> 'done'
OPTIONAL MATCH (c:Connection)-[:BLOCKED_BY]->(t) WHERE c.state <> 'pq'
RETURN t.id AS task, collect(c.id) AS connections, count(c) AS degree
ORDER BY degree DESC, task
