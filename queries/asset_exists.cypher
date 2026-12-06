// asset_exists.cypher — is this name a data asset?
// Inputs: $n. Outputs: n.
MATCH (d:DataAsset {name: $n}) RETURN d.name AS n
