// negotiation_inputs.cypher — everything the negotiation model needs for each connection.
// Inputs: $ids (list of connection ids, or null for all).
// Outputs: one row per connection: client/server name, policy, override list, and each
//          side's library groups as [{g, d (default?), r (rank)}] in rank order.
MATCH (c:Connection)-[:CLIENT]->(cs:Service)-[:RUNS]->(:Runtime)-[:USES_TLS]->(cl:TlsLib)
MATCH (c)-[:SERVER]->(ss:Service)-[:RUNS]->(:Runtime)-[:USES_TLS]->(sl:TlsLib)
WHERE $ids IS NULL OR c.id IN $ids
MATCH (cl)-[cr:SUPPORTS]->(cg:Group)
WITH c, cs, ss, cl, sl, cr, cg ORDER BY cr.rank
WITH c, cs, ss, cl, sl, collect({g: cg.name, d: cr.default}) AS client_lib
MATCH (sl)-[sr:SUPPORTS]->(sg:Group)
WITH c, cs, ss, cl, sl, client_lib, sr, sg ORDER BY sr.rank
WITH c, cs, ss, cl, sl, client_lib, collect({g: sg.name, d: sr.default}) AS server_lib
RETURN c.id AS id, c.tls AS tls, c.encrypted AS encrypted,
       cs.name AS client, cs.tls_policy AS client_policy, cs.groups_override AS client_override, cl.id AS client_lib_id, client_lib,
       ss.name AS server, ss.tls_policy AS server_policy, ss.groups_override AS server_override, sl.id AS server_lib_id, server_lib
ORDER BY id
