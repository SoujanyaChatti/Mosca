// service_stack.cypher — one service's runtime, library and all its library's groups.
// Inputs: $service. Outputs: runtime, lib, policy, override, lib groups [{g, d, pq}] in rank order.
MATCH (s:Service {name: $service})-[:RUNS]->(r:Runtime)-[:USES_TLS]->(l:TlsLib)-[x:SUPPORTS]->(g:Group)
WITH s, r, l, x, g ORDER BY x.rank
RETURN s.name AS service, r.id AS runtime, l.id AS lib, s.tls_policy AS policy, s.groups_override AS override,
       collect({g: g.name, d: x.default, pq: g.pq}) AS groups
