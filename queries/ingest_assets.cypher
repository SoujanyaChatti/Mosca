// ingest_assets.cypher — data assets (assumed x) and FLOWS_OVER edges with hop, provenance, source.
// Inputs: $assets, $flows. Outputs: none. (Two statements.)
UNWIND $assets AS r MERGE (d:DataAsset {name: r.name}) SET d += r.props;
UNWIND $flows AS r MATCH (d:DataAsset {name: r.asset}), (c:Connection {id: r.conn})
MERGE (d)-[f:FLOWS_OVER]->(c) SET f.hop = r.hop, f.prov = r.prov, f.source = r.source
