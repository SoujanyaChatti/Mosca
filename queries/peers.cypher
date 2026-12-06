// peers.cypher — every connection touching a service, with each side's capability and outcome.
// Inputs: $service. Outputs: connection, role of $service, peer, libraries, groups, state, group.
MATCH (me:Service {name: $service})
MATCH (c:Connection)-[r:CLIENT|SERVER]->(me)
MATCH (c)-[r2:CLIENT|SERVER]->(peer:Service) WHERE peer <> me
MATCH (me)-[:RUNS]->(:Runtime)-[:USES_TLS]->(ml:TlsLib)
MATCH (peer)-[:RUNS]->(:Runtime)-[:USES_TLS]->(pl:TlsLib)
RETURN c.id AS connection, type(r) AS my_role, peer.name AS peer,
       ml.id AS my_lib, me.tls_policy AS my_policy, pl.id AS peer_lib, peer.tls_policy AS peer_policy,
       CASE type(r) WHEN 'CLIENT' THEN c.client_groups ELSE c.server_groups END AS my_groups,
       CASE type(r) WHEN 'CLIENT' THEN c.server_groups ELSE c.client_groups END AS peer_groups,
       CASE type(r) WHEN 'CLIENT' THEN c.server_pq ELSE c.client_pq END AS peer_offers_pq,
       c.state AS state, c.group AS negotiated
ORDER BY connection
