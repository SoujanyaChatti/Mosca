// connection_counts.cypher — connections by negotiated state (pq/classical/broken/plaintext).
// Inputs: none. Outputs: state, n, plus how many are encrypted as shipped.
MATCH (c:Connection)
RETURN c.state AS state, count(c) AS n, sum(CASE WHEN c.encrypted_as_shipped THEN 1 ELSE 0 END) AS encrypted_as_shipped
ORDER BY state
