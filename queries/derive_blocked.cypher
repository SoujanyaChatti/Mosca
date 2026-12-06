// derive_blocked.cypher — which upgrade tasks block each non-PQ connection, and coupled pairs.
// A side blocks a connection when its active group list has no PQ group; the blocking task
// is that service's terminal task (the last step of its upgrade chain).
// Inputs: none. Outputs: (Connection)-[:BLOCKED_BY {side}]->(Task), (Task)-[:COUPLED_WITH]-(Task).
MATCH (c:Connection)-[:CLIENT]->(s:Service)<-[:TARGETS]-(t:Task {terminal: true})
WHERE c.state IN ['classical', 'broken'] AND NOT c.client_pq
MERGE (c)-[b:BLOCKED_BY]->(t) SET b.side = 'client', b.prov = 'computed';
MATCH (c:Connection)-[:SERVER]->(s:Service)<-[:TARGETS]-(t:Task {terminal: true})
WHERE c.state IN ['classical', 'broken'] AND NOT c.server_pq
MERGE (c)-[b:BLOCKED_BY]->(t) SET b.side = 'server', b.prov = 'computed';
MATCH (c:Connection)-[:BLOCKED_BY {side: 'client'}]->(a:Task), (c)-[:BLOCKED_BY {side: 'server'}]->(b:Task)
WHERE a.id < b.id
MERGE (a)-[k:COUPLED_WITH]-(b) SET k.prov = 'computed'
