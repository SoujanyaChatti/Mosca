// explorer_evidence.cypher — real OpenSSL handshake Evidence attached to connections (make explorer).
// Inputs: none. Outputs: one row per Evidence node: connection, case, real state/group, agreement, OpenSSL build.
MATCH (c:Connection)-[:EVIDENCED_BY]->(e:Evidence)
RETURN c.id AS connection, e.case AS case, e.state AS state, e.negotiated_group AS negotiated,
       e.agrees_with_model AS agrees, e.at AS openssl
ORDER BY connection, case
