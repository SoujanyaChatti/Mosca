// connections_of.cypher — ids of every connection where a service is client or server.
// Inputs: $s (service name). Outputs: id.
MATCH (c:Connection)-[:CLIENT|SERVER]->(:Service {name: $s}) RETURN c.id AS id ORDER BY id
