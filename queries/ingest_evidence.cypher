// ingest_evidence.cypher — real OpenSSL handshake results (results/handshakes.json) as Evidence.
// Inputs: $rows. Outputs: none. (Two statements.)
UNWIND $rows AS r MERGE (e:Evidence {id: r.id}) SET e += r.props;
UNWIND $rows AS r MATCH (e:Evidence {id: r.id}), (c:Connection {id: r.conn}) MERGE (c)-[v:EVIDENCED_BY]->(e) SET v.prov = 'measured'
