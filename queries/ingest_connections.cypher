// ingest_connections.cypher — reified connections with CLIENT and SERVER edges.
// Inputs: $rows. Outputs: none. (Two statements.)
UNWIND $rows AS r MERGE (c:Connection {id: r.id}) SET c += r.props;
UNWIND $rows AS r MATCH (c:Connection {id: r.id}), (a:Service {name: r.client}), (s:Service {name: r.server})
MERGE (c)-[:CLIENT]->(a) MERGE (c)-[:SERVER]->(s)
