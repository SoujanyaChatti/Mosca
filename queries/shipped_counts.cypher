// shipped_counts.cypher — how many connections exist and how many are plaintext as shipped (measured).
// Inputs: none. Outputs: n, plain.
MATCH (c:Connection)
RETURN count(c) AS n, sum(CASE WHEN c.encrypted_as_shipped THEN 0 ELSE 1 END) AS plain
