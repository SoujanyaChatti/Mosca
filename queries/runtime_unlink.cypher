// runtime_unlink.cypher — detach a service from its current runtime (first half of an upgrade).
// Inputs: $s (service). Outputs: none.
MATCH (s:Service {name: $s})-[r:RUNS]->(:Runtime) DELETE r
