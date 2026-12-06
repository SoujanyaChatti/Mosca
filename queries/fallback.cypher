// fallback.cypher — Q2: silent fallback. A connection where at least one endpoint's library
// supports a PQ group, yet the pair negotiates a classical group.
// Inputs: none. Outputs: connection, both sides with library + active group lists, negotiated
//         group, the reason, and the task(s) that would fix it.
MATCH (c:Connection {fallback: true})-[:CLIENT]->(cs:Service)-[:RUNS]->(:Runtime)-[:USES_TLS]->(cl:TlsLib)
MATCH (c)-[:SERVER]->(ss:Service)-[:RUNS]->(:Runtime)-[:USES_TLS]->(sl:TlsLib)
WHERE c.state = 'classical'
OPTIONAL MATCH (c)-[b:BLOCKED_BY]->(t:Task) WHERE t.status <> 'done'
WITH c, cs, ss, cl, sl, collect(DISTINCT t.id) AS fix
OPTIONAL MATCH (d:DataAsset)-[:FLOWS_OVER]->(c)
WITH c, cs, ss, cl, sl, fix, collect(DISTINCT d.name) AS assets
RETURN c.id AS connection, c.protocol AS protocol, c.group AS negotiated,
       cs.name AS client, cl.name + ' ' + cl.version AS client_lib, c.client_groups AS client_groups, c.client_pq AS client_pq,
       ss.name AS server, sl.name + ' ' + sl.version AS server_lib, c.server_groups AS server_groups, c.server_pq AS server_pq,
       c.reason AS reason, fix, assets
ORDER BY size(assets) DESC, connection
