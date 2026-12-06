// set_negotiation.cypher — write computed negotiation outcomes back onto connections.
// Inputs: $rows = [{id, state, group, fallback, reason, client_groups, server_groups, client_pq, server_pq}].
// Outputs: none. Replaces the (Connection)-[:NEGOTIATES]->(Group) edge (prov: computed).
UNWIND $rows AS r
MATCH (c:Connection {id: r.id})
OPTIONAL MATCH (c)-[old:NEGOTIATES]->(:Group)
DELETE old
WITH c, r
SET c.state = r.state, c.group = r.group, c.fallback = r.fallback, c.reason = r.reason,
    c.client_groups = r.client_groups, c.server_groups = r.server_groups,
    c.client_pq = r.client_pq, c.server_pq = r.server_pq
WITH c, r WHERE r.group IS NOT NULL
MATCH (g:Group {name: r.group})
MERGE (c)-[n:NEGOTIATES]->(g)
SET n.prov = 'computed'
