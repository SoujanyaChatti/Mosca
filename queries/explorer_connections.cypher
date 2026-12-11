// explorer_connections.cypher — every reified connection with both endpoints, the computed
// negotiation, open blocking tasks and the data assets that flow over it (make explorer).
// Inputs: none. Outputs: one row per connection; blockers and flows as lists of maps
//         (OPTIONAL MATCH misses appear as maps with null values; the caller drops them).
MATCH (c:Connection)-[:CLIENT]->(cs:Service)
MATCH (c)-[:SERVER]->(ss:Service)
OPTIONAL MATCH (c)-[b:BLOCKED_BY]->(t:Task) WHERE t.status <> 'done'
WITH c, cs, ss, collect(DISTINCT {task: t.id, side: b.side}) AS blockers
OPTIONAL MATCH (d:DataAsset)-[f:FLOWS_OVER]->(c)
WITH c, cs, ss, blockers, collect(DISTINCT {asset: d.name, hop: f.hop, prov: f.prov, source: f.source}) AS flows
RETURN c.id AS id, cs.name AS client, ss.name AS server, c.protocol AS protocol, c.port AS port,
       c.state AS state, c.group AS negotiated, c.fallback AS fallback, c.reason AS reason,
       c.client_groups AS client_groups, c.server_groups AS server_groups,
       c.client_pq AS client_pq, c.server_pq AS server_pq,
       c.encrypted_as_shipped AS encrypted_as_shipped, c.tls AS tls, c.tls_prov AS tls_prov,
       c.source AS source, c.via AS via, c.prov AS prov, blockers, flows
ORDER BY id
