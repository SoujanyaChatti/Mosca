// ingest_crypto.cypher — aggregated CBOM crypto assets and USES_CRYPTO edges.
// Inputs: $rows, $linked. Outputs: none. (Two statements.)
UNWIND $rows AS r MERGE (a:CryptoAsset {id: r.id}) SET a += r.props;
UNWIND $linked AS r MATCH (a:CryptoAsset {id: r.id}), (s:Service {name: r.service})
MERGE (s)-[u:USES_CRYPTO]->(a) SET u.prov = 'measured'
