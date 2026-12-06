// set_policy.cypher — set a service's TLS group policy (default | hybrid | pq_strict).
// Inputs: $s, $p, $keep_strict (true: do not downgrade a pq_strict service). Outputs: none.
MATCH (s:Service {name: $s}) WHERE NOT ($keep_strict AND s.tls_policy = 'pq_strict') SET s.tls_policy = $p
