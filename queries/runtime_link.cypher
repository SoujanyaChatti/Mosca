// runtime_link.cypher — attach a service to its upgrade-target runtime (second half of an upgrade).
// Inputs: $s (service), $rt (runtime id). Outputs: none.
MATCH (s:Service {name: $s}), (n:Runtime {id: $rt}) MERGE (s)-[:RUNS]->(n)
