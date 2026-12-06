// ingest_tasks.cypher — upgrade tasks, TARGETS and REQUIRES.
// Inputs: $tasks, $targets, $requires. Outputs: none. (Three statements.)
UNWIND $tasks AS r MERGE (t:Task {id: r.id}) SET t += r.props;
UNWIND $targets AS r MATCH (t:Task {id: r.id}), (s:Service {name: r.target}) MERGE (t)-[:TARGETS]->(s);
UNWIND $requires AS r MATCH (a:Task {id: r.a}), (b:Task {id: r.b}) MERGE (a)-[q:REQUIRES]->(b) SET q.prov = 'computed'
