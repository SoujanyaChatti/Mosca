// blocked_connections.cypher — connections blocked by any of the given tasks, with their current state.
// Inputs: $ids. Outputs: id, state, group.
MATCH (c:Connection)-[:BLOCKED_BY]->(t:Task) WHERE t.id IN $ids
RETURN DISTINCT c.id AS id, c.state AS state, c.group AS group ORDER BY id
