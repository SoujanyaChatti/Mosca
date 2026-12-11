// explorer_services.cypher — every service with its runtime, TLS library and crypto-asset inventory,
// for the explorer snapshot (make explorer).
// Inputs: none. Outputs: one row per service: name, language, image, policy, runtime, TLS library,
//         provenance, and counts of quantum-vulnerable crypto assets found by the CBOM scan.
MATCH (s:Service)-[:RUNS]->(r:Runtime)-[:USES_TLS]->(l:TlsLib)
OPTIONAL MATCH (s)-[:USES_CRYPTO]->(a:CryptoAsset)
WITH s, r, l, sum(coalesce(a.count, 0)) AS crypto_assets,
     sum(CASE WHEN a.quantum_vulnerable THEN coalesce(a.count, 0) ELSE 0 END) AS crypto_qv,
     sum(coalesce(a.valid_after_2030, 0)) AS crypto_after_2030
RETURN s.name AS name, s.language AS language, s.image AS image, s.source AS source, s.prov AS prov,
       s.tls_policy AS policy, s.override_source AS override_source,
       r.name + ' ' + r.version AS runtime, r.prov AS runtime_prov, r.source AS runtime_source,
       l.id AS lib_id, l.name + ' ' + l.version AS lib, l.source AS lib_source, l.verified AS lib_verified,
       crypto_assets, crypto_qv, crypto_after_2030
ORDER BY name
