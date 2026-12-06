// evidence_write.cypher — attach completion evidence to tasks.
// Inputs: $ev (evidence id), $kind, $at, $ids, $agent. Outputs: none.
MERGE (e:Evidence {id: $ev}) SET e.kind = $kind, e.at = $at, e.prov = 'computed'
WITH e UNWIND $ids AS id MATCH (t:Task {id: id}) SET t.owner = $agent MERGE (t)-[:EVIDENCED_BY]->(e)
