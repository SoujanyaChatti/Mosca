// explain_asset.cypher — the hops a data asset crosses, in hop order, with their state and blockers.
// Inputs: $name. Outputs: hop number, connection, state, negotiated group, flow provenance/source, blocking tasks.
MATCH (d:DataAsset {name: $name})-[f:FLOWS_OVER]->(c:Connection)
OPTIONAL MATCH (c)-[b:BLOCKED_BY]->(t:Task) WHERE t.status <> 'done'
RETURN f.hop AS hop, c.id AS connection, c.state AS state, c.group AS negotiated, c.reason AS reason,
       f.prov AS prov, f.source AS source, collect({task: t.id, side: b.side}) AS blockers
ORDER BY hop, connection
