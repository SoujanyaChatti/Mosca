// ingest_capabilities.cypher — groups, TLS libraries and SUPPORTS edges from data/pqc_support.yaml.
// Inputs: $groups, $libs, $supports. Outputs: none. (Three statements.)
UNWIND $groups AS r MERGE (g:Group {name: r.name}) SET g += r.props;
UNWIND $libs AS r MERGE (l:TlsLib {id: r.id}) SET l += r.props;
UNWIND $supports AS r MATCH (l:TlsLib {id: r.lib}), (g:Group {name: r.group})
MERGE (l)-[s:SUPPORTS]->(g) SET s.rank = r.rank, s.default = r.default, s.source = r.source, s.prov = 'measured'
