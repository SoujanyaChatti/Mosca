// explain_connection.cypher — one connection's negotiation outcome and its blocking tasks.
// Inputs: $id. Outputs: id, state, grp, reason, client/server groups, source, blockers.
MATCH (c:Connection {id: $id})
OPTIONAL MATCH (c)-[b:BLOCKED_BY]->(t:Task)
RETURN c.id AS id, c.state AS state, c.group AS grp, c.reason AS reason,
       c.client_groups AS client_groups, c.server_groups AS server_groups, c.source AS source,
       collect({task: t.id, side: b.side, status: t.status}) AS blockers
