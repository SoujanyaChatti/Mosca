// false_done_write.cypher — record a 'done' report that was still classical (or a refused attempt).
// Inputs: $id, $agent, $task, $at, $reason. Outputs: none.
MERGE (f:FalseDone {id: $id}) SET f.agent = $agent, f.task = $task, f.at = $at, f.reason = $reason, f.prov = 'computed'
