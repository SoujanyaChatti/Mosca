// claim_write.cypher — claim tasks for an agent (caller has checked availability in the same txn).
// Inputs: $ids, $agent, $at. Outputs: none.
MERGE (a:Agent {id: $agent})
WITH a UNWIND $ids AS id MATCH (t:Task {id: id})
SET t.owner = $agent, t.status = 'claimed'
MERGE (a)-[c:CLAIMED]->(t) SET c.at = $at
