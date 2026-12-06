// ingest_services.cypher — runtimes (+ USES_TLS) and services (+ RUNS).
// Inputs: $runtimes, $services. Outputs: none. (Four statements.)
UNWIND $runtimes AS r MERGE (n:Runtime {id: r.id}) SET n += r.props;
UNWIND $runtimes AS r MATCH (n:Runtime {id: r.id}), (l:TlsLib {id: r.lib}) MERGE (n)-[u:USES_TLS]->(l) SET u.prov = 'measured';
UNWIND $services AS r MERGE (s:Service {name: r.name}) SET s += r.props;
UNWIND $services AS r MATCH (s:Service {name: r.name}), (n:Runtime {id: r.runtime}) MERGE (s)-[:RUNS]->(n)
